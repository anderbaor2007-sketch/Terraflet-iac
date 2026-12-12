# TerraFleet

Plataforma de alquiler de maquinaria pesada. Toda la infraestructura se define con Terraform en AWS y se despliega con GitHub Actions.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `iac/` | Terraform: `main.tf` y los módulos de `iac/modules/` |
| `iac/ambientes/` | Variables y estado remoto de cada ambiente (`dev`, `prod`) |
| `iac/bootstrap/` | Se aplica una sola vez: bucket del estado remoto y roles OIDC para GitHub |
| `backend/` | Funciones Lambda en Python (`funciones/`) y código compartido (`comun/`) |
| `database/` | SQL de Aurora (esquema, permisos y datos de ejemplo) y `fotos/` con las imágenes de ejemplo de los equipos |
| `frontend/` | Sitio web (HTML, `css/` y `js/` por vistas y componentes) |
| `simulador/` | Simulador de telemetría de los equipos |
| `.github/` | Workflows, acción compuesta, plantilla de PR y Dependabot |

## Fotos de ejemplo

Las imágenes de `database/fotos/` se suben solas al bucket de fotos en cada despliegue. El nombre del archivo debe ser el código del equipo, por ejemplo `EQ-001.jpg`. Acepta `jpg`, `jpeg`, `png` y `webp`. Los PDF de términos van en `database/fotos/terminos/` con el código de la empresa, por ejemplo `EMP-001.pdf`. La extensión debe coincidir con el contenido real del archivo, o la validación del sistema lo elimina.

## Ambientes

| | dev | prod |
| --- | --- | --- |
| Rama | `development` | `main` |
| Aurora | 1 instancia, hasta 2 ACU | 2 instancias (alta disponibilidad), hasta 8 ACU |
| Protección de datos | no | sí |
| Aprobación manual al desplegar | no | sí (environment `prod`) |
| Estado de Terraform | `terrafleet/dev/terraform.tfstate` | `terrafleet/prod/terraform.tfstate` |

Los recursos llevan el prefijo `terrafleet-dev` o `terrafleet-prod`, así que ambos pueden convivir en la misma cuenta.

## Ramas y pull requests

```
feature/<nombre>-<tema>  ->  development  ->  main
```

- `main` y `development` son permanentes y están protegidas: solo se cambian con un PR cuyos checks estén en verde.
- `main` solo recibe PR desde `development`. `development` recibe PR desde `feature/*`, `fix/*`, `docs/*`, `ci/*` o `chore/*`.
- Cada integrante trabaja en su rama `feature/<nombre>-<tema>` y abre PR hacia `development`.
- Cuando `development` está estable, un PR de `development` a `main` publica en prod.
- Commits convencionales: `feat:`, `fix:`, `docs:`, `ci:`, `chore:`, `refactor:`.

## Workflows

| Workflow | Cuándo corre | Qué hace |
| --- | --- | --- |
| `control-promocion.yml` | PR | Exige el orden `feature/*` → `development` → `main` y títulos con formato `tipo: resumen` |
| `validar.yml` | PR y antes de cada despliegue | `terraform fmt`, `validate`, lint con ruff y pruebas unitarias |
| `seguridad.yml` | PR que toca `iac/` | Checkov sobre el Terraform (por ahora no bloquea) |
| `costos.yml` | PR que toca `iac/` | Infracost comenta la diferencia de costo mensual |
| `plan.yml` | PR | `terraform plan` del ambiente destino, comentado en el PR |
| `desplegar-dev.yml` | Push a `development` | Valida, aplica en dev y corre el smoke test |
| `desplegar-prod.yml` | Push a `main` | Valida, muestra el plan, aplica en prod tras aprobación y corre el smoke test |
| `smoke-test.yml` | Tras cada despliegue o manual | Comprueba que el sitio responde, que sus archivos existen y que la API exige token |
| `plan-ambientes.yml` | Manual | Muestra el plan de dev y de prod, para revisar antes de promover |
| `plan-destruccion.yml` | Manual | Muestra qué se destruiría en un ambiente, sin borrar nada |
| `verificar-oidc.yml` | Manual | Comprueba que GitHub puede asumir los roles de AWS |
| `destruir.yml` | Manual | Destruye `dev` o `prod`; hay que escribir el nombre del ambiente |

```mermaid
flowchart LR
  F[feature/*] -->|PR| D[development]
  D -->|PR| M[main]
  F -.-> V[validar, plan, seguridad, costos]
  D --> DD[desplegar-dev] --> AD[AWS dev]
  M --> DP[desplegar-prod] -->|aprobación| AP[AWS prod]
```

GitHub se conecta a AWS con OIDC: no hay claves de acceso guardadas. Los PR usan un rol de solo lectura y los despliegues usan un rol por ambiente.

## Puesta en marcha (una sola vez)

1. **Bootstrap en AWS.** Con tus credenciales de administrador:

   ```powershell
   cd iac\bootstrap
   terraform init
   terraform apply
   terraform output variables_github
   ```

   Si la cuenta ya tiene el proveedor OIDC de GitHub, usa `terraform apply "-var=crear_proveedor_oidc=false"`. Si el repositorio no es `anderbaor2007-sketch/Terraflet-iac`, agrega `"-var=repositorio=dueño/nombre"` con las mayúsculas exactas.

2. **Variables del repositorio** (Settings > Secrets and variables > Actions > Variables). Crea una por cada línea que mostró `variables_github`: `AWS_REGION`, `ESTADO_BUCKET`, `ROL_PLAN`, `ROL_DEV`, `ROL_PROD`.

3. **Secretos del repositorio** (misma pantalla, pestaña Secrets). Cada valor va en una sola línea:

   | Secreto | Ejemplo |
   | --- | --- |
   | `CORREO_REMITENTE` | `remitente@ejemplo.com` |
   | `CORREOS_VERIFICADOS` | `["empresa@ejemplo.com"]` |
   | `USUARIOS_DEMO` | `[{"correo":"admin@ejemplo.com","grupo":"administradores"},{"correo":"empresa@ejemplo.com","grupo":"empresas","empresa_id":"EMP-001"}]` |
   | `CLAVES_USUARIOS` | `{"admin@ejemplo.com":"Clave@1234","empresa@ejemplo.com":"Clave@5678"}` |
   | `INFRACOST_API_KEY` | clave gratuita de infracost.io |

4. **Environments** (Settings > Environments): crea `dev` sin reglas y `prod` con *Required reviewers*.

5. **Comprobar el acceso a AWS.** Ejecuta a mano el workflow *Verificar AWS OIDC* con alcance `plan` y luego `dev`. Si falla, revisa que el nombre del repositorio del bootstrap coincida exacto.

6. **Protección de ramas** (Settings > Branches): para `main` y `development` exige PR con al menos una aprobación y que pasen los checks *Control de promoción*, *Terraform fmt y validate*, *Python lint y pruebas* y *Terraform plan*. Marca también no permitir saltarse las reglas.

## Desplegar a mano desde tu PC

```powershell
cd iac
terraform init "-backend-config=ambientes/dev.backend.hcl" "-backend-config=bucket=<ESTADO_BUCKET>"
terraform plan "-var-file=ambientes/dev.tfvars" "-out=plan.tfplan"
terraform apply "plan.tfplan"
```

Para tus datos locales crea `iac/terraform.tfvars` (copia de `terraform.tfvars.example`) y `iac/credenciales.auto.tfvars` (copia de `credenciales.auto.tfvars.example`). Ambos están en `.gitignore` y no se suben.

Si cambias de ambiente en la misma carpeta, repite `terraform init` con `-reconfigure`.

## Antes de abrir un PR

```powershell
cd iac
terraform fmt -recursive
terraform validate
```

## Seguridad

- Los `.tfvars` con datos reales, `credenciales.auto.tfvars` y los estados `*.tfstate` nunca se suben a Git.
- El estado remoto vive en un bucket S3 cifrado, versionado y sin acceso público, con bloqueo nativo.
- Las contraseñas de las cuentas demo se guardan como secretos de GitHub, no en el código.
- El administrador recibe un código de 6 dígitos por correo en cada inicio de sesión.

## Costos

Aurora es lo más caro del proyecto porque cada instancia cobra mientras esté encendida. Destruye dev cuando no lo uses con el workflow `destruir.yml` o con `terraform destroy`.
