import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deploy

YML = """\
spring:
  application: {name: orders}
  profiles: {active: "${SPRING_PROFILES_ACTIVE:h2}"}
build: @project.version@
payments:
  base-url: ${PAYMENTS_URL:http://localhost:9000}
topics: {placed: orders.placed}
---
spring.config.activate.on-profile: h2
spring.datasource.url: jdbc:h2:mem:x;MODE=MySQL
---
spring.config.activate.on-profile: pg
spring.datasource.url: jdbc:postgresql://${DATABASE_HOST:localhost}:5432/orders
"""
KOTLIN = """\
package shop
// @FeignClient(name = "old-service")
@FeignClient(name = "stock-service")
interface Stock
@FeignClient(name = "pay", url = "\\${payments.base-url}")
interface Pay
class Listener {
    @KafkaListener(topics = ["\\${topics.placed}", "refunds"], groupId = "g")
    fun on(m: String) {}
}
"""
ROUTE = {"name": "r"}


def workload(env, env_from=(), *more):
    pod = {"containers": [{"name": "orders", "env": env, "envFrom": list(env_from)}]}
    return [{"kind": "Deployment", "metadata": {"name": "orders"}, "spec": {"template": {"spec": pod}}}, *more]


def val(**kw):
    return [{"name": k, "value": v} for k, v in kw.items()]


def service(name):
    return {"kind": "Service", "metadata": {"name": name}}


class Spring(unittest.TestCase):
    def setUp(self):
        self.src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.src)
        gradle = 'dependencies {\n    implementation("org.postgresql:postgresql:42")\n}\n'
        files = {"src/main/resources/application.yml": YML, "src/main/kotlin/A.kt": KOTLIN, "build.gradle.kts": gradle}
        for file, text in files.items():
            (self.src / file).parent.mkdir(parents=True, exist_ok=True)
            (self.src / file).write_text(text)

    def row(self, docs):
        return deploy.resolve("orders", self.src, ROUTE, "e", docs, "f:1", {})

    def db(self, docs):
        return deploy.database(self.row(docs))["provider"]

    def test_profile_decides_the_database(self):
        self.assertEqual(self.db(workload([])), "H2, in memory")
        pg = workload(val(SPRING_PROFILES_ACTIVE="pg", DATABASE_HOST="db.shop.svc"), (), service("db"))
        self.assertEqual(self.db(pg), "db, in the cluster")
        self.assertEqual(self.db(pg[:1]), "db.shop.svc, not defined in these files")

    def test_host_without_the_profile_is_reported_not_believed(self):
        row = self.row(workload(val(DATABASE_HOST="db"), (), service("db")))
        self.assertEqual(deploy.database(row)["provider"], "H2, in memory")
        self.assertIn("DATABASE_HOST is set to db", " ".join(row["warnings"]))

    def test_a_provisioned_database_is_named(self):
        rds = val(SPRING_PROFILES_ACTIVE="pg", DATABASE_HOST="x.abc.eu-west-1.rds.amazonaws.com")
        self.assertEqual(self.db(workload(rds)), "AWS RDS")
        entry = {"kind": "ServiceEntry", "metadata": {"name": "orders-db"}, "spec": {"addresses": ["10.9.0.3"]}}
        private = val(SPRING_PROFILES_ACTIVE="pg", DATABASE_HOST="10.9.0.3")
        self.assertEqual(self.db(workload(private, (), entry)), "orders-db, outside the cluster")

    def test_missing_host_is_not_called_a_dependency(self):
        self.assertIn("localhost", self.db(workload(val(SPRING_PROFILES_ACTIVE="pg"))))

    def test_environment_beats_the_file(self):
        url = "jdbc:mysql://u:hunter2@big-db:3306/x?password=hunter2"
        env = val(SPRING_PROFILES_ACTIVE="pg", SPRING_DATASOURCE_URL=url)
        row = self.row(workload(env))
        self.assertEqual(deploy.database(row)["provider"], "big-db, not defined in these files")
        self.assertNotIn("hunter2", json.dumps(row))

    def test_a_setting_without_a_default_is_called_missing(self):
        yml = self.src / "src/main/resources/application.yml"
        yml.write_text(YML.replace("${DATABASE_HOST:localhost}", "${DATABASE_HOST}"))
        row = self.row(workload(val(SPRING_PROFILES_ACTIVE="pg")))
        self.assertEqual(deploy.database(row)["kind"], "broken")
        self.assertIn("needs DATABASE_HOST, which is not set, so the app would not start", " ".join(row["warnings"]))

    def test_secret_values_are_reported_as_unknown(self):
        ref = [{"name": "SPRING_DATASOURCE_URL", "valueFrom": {"secretKeyRef": {"name": "s", "key": "url"}}}]
        self.assertEqual(self.db(workload(ref)), "set by a Secret")
        row = self.row(workload([], [{"secretRef": {"name": "mystery"}}]))
        self.assertIn("mystery", " ".join(row["warnings"]))

    def test_feign_and_kafka_in_kotlin(self):
        env = val(PAYMENTS_URL="http://payments.shop:8080")
        found = self.row(workload(env, (), service("payments"), service("stock-service")))["uses"]
        uses = [(u["setting"], u["provider"], u["where"]) for u in found if "A.kt" in u["where"]]
        self.assertEqual(uses, [
            ("calls", "stock-service, in the cluster", "src/main/kotlin/A.kt:3"),
            ("calls", "payments, in the cluster", "src/main/kotlin/A.kt:5"),
            ("reads topic", "orders.placed", "src/main/kotlin/A.kt:8"),
            ("reads topic", "refunds", "src/main/kotlin/A.kt:8")])

    def test_gradle_driver(self):
        self.assertEqual(deploy.libraries(self.src),
                         [{"kind": "database driver", "name": "PostgreSQL", "where": "build.gradle.kts:2"}])

    def test_wrong_app_name_stops(self):
        with self.assertRaises(deploy.Unsupported):
            deploy.resolve("billing", self.src, ROUTE, "e", workload([]), "f:1", {})


class Crossplane(unittest.TestCase):
    def test_format_matches_go(self):
        self.assertEqual(deploy.go_format("%s://%v/x", ["mysql", "h"]), "mysql://h/x")
        self.assertEqual(deploy.go_format("fixed", ["app"]), "fixed%!(EXTRA string=app)")

    def test_mistakes_a_render_does_not_fail_on(self):
        made = {"db": {"apiVersion": "database.aws.upbound.io/v1beta1", "spec": {"name": "x%!(EXTRA string=app)"}},
                "ok": {"apiVersion": "rds.aws.upbound.io/v1beta1", "spec": {"name": "x"}}}
        found = list(deploy.mistakes(made))
        self.assertEqual(len(found), 2)
        self.assertIn("rds.aws.upbound.io does", found[0])
        self.assertIn("spec.name ends in", found[1])

    def test_unknown_patch_stops(self):
        with self.assertRaises(deploy.Unsupported):
            deploy.compose({}, [{"name": "a", "base": {}, "patches": [{"type": "PatchSet"}]}])


if __name__ == "__main__":
    unittest.main()
