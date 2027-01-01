"""Two small made-up repositories: an app called orders, and the platform that deploys it."""

import subprocess

APP = {
    "pom.xml": "<project>\n<dependency><groupId>org.postgresql</groupId></dependency>\n</project>\n",
    "src/main/resources/application.yml": """\
spring:
  application: {name: orders}
  profiles: {active: "${SPRING_PROFILES_ACTIVE:h2}"}
---
spring.config.activate.on-profile: h2
spring.datasource.url: jdbc:h2:mem:x
---
spring.config.activate.on-profile: pg
spring.datasource.url: jdbc:postgresql://${DATABASE_HOST:localhost}:5432/orders
""",
    "chart/Chart.yaml": "apiVersion: v2\nname: orders\nversion: 0.1.0\n",
    "chart/values.yaml": "profile: h2\nhost: ''\nurl: ''\n",
    "chart/values-local.yaml": "profile: pg\nhost: orders-db\n",
    "chart/templates/app.yaml": """\
apiVersion: apps/v1
kind: Deployment
metadata: {name: orders}
spec:
  template:
    spec:
      containers:
        - name: orders
          env:
            - {name: SPRING_PROFILES_ACTIVE, value: {{ .Values.profile | quote }}}
            {{- if .Values.host }}
            - {name: DATABASE_HOST, value: {{ .Values.host | quote }}}
            {{- end }}
            {{- if .Values.url }}
            - {name: SPRING_DATASOURCE_URL, value: {{ .Values.url | quote }}}
            {{- end }}
""",
    "crossplane/definition.yaml": """\
apiVersion: apiextensions.crossplane.io/v1
kind: CompositeResourceDefinition
metadata: {name: xorders}
spec:
  claimNames: {kind: OrdersApp}
  versions:
    - schema:
        openAPIV3Schema:
          properties: {spec: {properties: {parameters: {properties: {engine: {default: postgres}}}}}}
""",
    "crossplane/composition.yaml": """\
apiVersion: apiextensions.crossplane.io/v1
kind: Composition
metadata: {name: aws, labels: {provider: aws}}
spec:
  pipeline:
    - input:
        resources:
          - name: database
            base: {apiVersion: rds.aws.upbound.io/v1beta1, kind: Instance, spec: {forProvider: {}}}
            patches:
              - {fromFieldPath: spec.parameters.engine, toFieldPath: spec.forProvider.engine}
              - {type: ToCompositeFieldPath, fromFieldPath: status.atProvider.address, toFieldPath: status.host}
          - name: app
            base: {apiVersion: helm.crossplane.io/v1beta1, kind: Release, spec: {forProvider: {values: {profile: pg}}}}
            patches:
              - fromFieldPath: status.host
                toFieldPath: spec.forProvider.values.url
                transforms:
                  - {type: string, string: {type: Format, fmt: "jdbc:postgresql://%s:5432/orders"}}
""",
    "crossplane/release.yaml": """\
apiVersion: helm.crossplane.io/v1beta1
kind: Release
metadata: {name: orders}
spec:
  forProvider:
    values: {profile: pg}
    set:
      - {name: host, valueFrom: {secretKeyRef: {name: db-conn, key: host}}}
""",
    "crossplane/claim-aws.yaml": """\
apiVersion: example.org/v1
kind: OrdersApp
metadata: {name: orders}
spec:
  compositionSelector: {matchLabels: {provider: aws}}
  parameters: {size: small}
""",
}
KUSTOMIZATION = "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\n"
COMPONENT = "apiVersion: kustomize.config.k8s.io/v1alpha1\nkind: Component\n"
EXAMPLE = "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: deployment}\ndata: {host: example}\n"


def env(**settings):
    rows = "".join(f"            - {{name: {k}, value: {v}}}\n" for k, v in settings.items())
    return ("apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: orders}\nspec:\n  template:\n    spec:\n"
            f"      containers:\n        - name: orders\n          env:\n{rows}")


PLATFORM = {
    "apps/base/shop/kustomization.yaml": KUSTOMIZATION + "resources: [app.yaml]\n",
    "apps/base/shop/app.yaml": env(SPRING_PROFILES_ACTIVE="h2"),
    "apps/components/postgres/kustomization.yaml": COMPONENT + "resources: [db.yaml]\npatches: [{path: use.yaml}]\n",
    "apps/components/postgres/db.yaml": "apiVersion: v1\nkind: Service\nmetadata: {name: orders-db}\n",
    "apps/components/postgres/use.yaml": env(SPRING_PROFILES_ACTIVE="pg", DATABASE_HOST="orders-db"),
    "apps/components/small/kustomization.yaml": COMPONENT + "commonAnnotations: {size: small}\n",
    "apps/clouds/aws/kustomization.yaml": COMPONENT + "commonAnnotations: {cloud: aws}\n",
    "apps/overlays/aws/kustomization.yaml": KUSTOMIZATION + "resources: [../../base/shop, deployment.yaml]\n"
    "components: [../../components/small, ../../clouds/aws]\n",
    "apps/overlays/aws/deployment.yaml": EXAMPLE,
    "apps/overlays/local/kustomization.yaml": KUSTOMIZATION + "resources: [../../base/shop]\n"
    "components: [../../components/postgres]\n",
    "workspaces/aws/envs/dev.tfvars": 'region = "x"\ncomponents = [\n  "small", # "ignored"\n  "postgres",\n]\n',
    "workspaces/aws/envs/prod.tfvars": 'zones = ["a", "b"]\ncomponents = ["small"]\n',
}


def git(repo, *args):
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", "-C", repo, *who, *args], check=True, capture_output=True, text=True).stdout.strip()


def write(repo, files):
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)


def commit(repo, files):
    """Write the files, commit them and return the commit."""
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-q")
    write(repo, files)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "x")
    return git(repo, "rev-parse", "HEAD")


def both(root):
    commit(root / "projects/orders", APP)
    commit(root / "projects/platform", PLATFORM)
