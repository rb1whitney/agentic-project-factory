// Counts how often a customer is charged when shipping fails, using the demo shop's own checkout code.
// To run: copy this file into src/checkout of opentelemetry-demo 3.2.0 (commit a099e92e), then
//
//	go test -v -run TestThesis -count=1 .
package main

import (
	"context"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"strings"
	"testing"

	pb "github.com/open-telemetry/opentelemetry-demo/src/checkout/genproto/oteldemo"
	"go.opentelemetry.io/otel"
	"google.golang.org/grpc"
)

type shop struct {
	cart    []*pb.CartItem
	charges []*pb.ChargeRequest
	emails  int
}
type cartC struct {
	pb.CartServiceClient
	s *shop
}

func (c cartC) GetCart(context.Context, *pb.GetCartRequest, ...grpc.CallOption) (*pb.Cart, error) {
	return &pb.Cart{Items: c.s.cart}, nil
}
func (c cartC) EmptyCart(context.Context, *pb.EmptyCartRequest, ...grpc.CallOption) (*pb.Empty, error) {
	c.s.cart = nil
	return &pb.Empty{}, nil
}

type prodC struct{ pb.ProductCatalogServiceClient }

func (prodC) GetProduct(context.Context, *pb.GetProductRequest, ...grpc.CallOption) (*pb.Product, error) {
	return &pb.Product{Id: "p", PriceUsd: &pb.Money{CurrencyCode: "USD", Units: 100}}, nil
}

type curC struct{ pb.CurrencyServiceClient }

func (curC) Convert(_ context.Context, r *pb.CurrencyConversionRequest, _ ...grpc.CallOption) (*pb.Money, error) {
	return r.From, nil
}

type payC struct {
	pb.PaymentServiceClient
	s *shop
}

func (p payC) Charge(_ context.Context, r *pb.ChargeRequest, _ ...grpc.CallOption) (*pb.ChargeResponse, error) {
	p.s.charges = append(p.s.charges, r)
	return &pb.ChargeResponse{TransactionId: fmt.Sprint("tx", len(p.s.charges))}, nil
}

func TestThesis(t *testing.T) {
	logger = slog.New(slog.NewTextHandler(io.Discard, nil))
	tracer = otel.Tracer("t")
	for _, c := range []struct {
		name                      string
		quoteOK, shipOK           bool
		charges, orders, cartLeft int
	}{
		{"everything works, one try", true, true, 1, 1, 0},
		{"shipping fully down, two tries", false, false, 0, 0, 1},
		{"only the booking call fails, two tries", true, false, 2, 0, 1},
	} {
		s := &shop{cart: []*pb.CartItem{{ProductId: "p", Quantity: 1}}}
		rt := roundTripperFunc(func(r *http.Request) (*http.Response, error) {
			code, body := 200, `{"cost_usd":{"currency_code":"USD","units":5},"tracking_id":"t1"}`
			if strings.Contains(r.URL.Path, "get-quote") && !c.quoteOK || strings.Contains(r.URL.Path, "ship-order") && !c.shipOK {
				code = 500
			}
			if strings.Contains(r.URL.Path, "confirmation") {
				s.emails++
			}
			return &http.Response{StatusCode: code, Body: io.NopCloser(strings.NewReader(body)), Header: http.Header{}}, nil
		})
		cs := &checkout{shippingSvcAddr: "http://ship", emailSvcAddr: "http://mail", httpClient: &http.Client{Transport: rt},
			cartSvcClient: cartC{s: s}, productCatalogSvcClient: prodC{}, currencySvcClient: curC{}, paymentSvcClient: payC{s: s}}
		orders, tries, last := 0, 0, ""
		for tries < 2 && orders == 0 {
			tries++
			if _, err := cs.PlaceOrder(context.Background(), &pb.PlaceOrderRequest{UserId: "u", UserCurrency: "USD", Email: "a@example.com", Address: &pb.Address{}, CreditCard: &pb.CreditCardInfo{}}); err == nil {
				orders++
			} else {
				last = err.Error()
			}
		}
		taken := int64(0)
		for _, r := range s.charges {
			taken += r.Amount.Units
		}
		fmt.Printf("%-40s tries=%d charges=%d taken=$%d orders=%d items-left-in-cart=%d emails=%d %s\n", c.name, tries, len(s.charges), taken, orders, len(s.cart), s.emails, last)
		if len(s.charges) != c.charges || orders != c.orders || len(s.cart) != c.cartLeft {
			t.Errorf("%s: not as predicted", c.name)
		}
	}
}
