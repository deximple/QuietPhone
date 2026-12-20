<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Tu Mac sigue siendo tuyo. Tu agente recibe un iPhone.**

Una herramienta de línea de comandos que permite a un agente de IA local leer y tocar un iPhone a través de Duplicación del iPhone (iPhone Mirroring),
mientras tú sigues escribiendo en otra app. Si no puede hacerlo sin molestarte, se niega.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
[![0.13.1 alpha](https://img.shields.io/badge/v0.13.1-alpha-0A84FF?style=flat-square)](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · **Español**

<a href="#instalación"><img src="https://img.shields.io/badge/Empezar-Instalar%20QuietPhone-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="Empezar: instalar QuietPhone"></a>

</div>

## Control por voz desde el Mac

[Instalación y permisos](docs/live.md) · [Rendimiento y límites](docs/performance-0.13.1.md)

Abre QuietPhone y prueba «Find Clock» en la vista previa. La interfaz está en coreano y la voz admite coreano e inglés de EE. UU. Para usar el teléfono, conecta la duplicación manualmente y confirma la ventana y las acciones permitidas. La interpretación es local por defecto. Si eliges agy (Gemini), Claude Code, Codex o Grok CLI, las instrucciones admitidas pueden llegar al proveedor y consumir cuota.

**Alfa 0.13.1** · Tras la [instalación](#instalación), prueba QuietPhone sin iPhone ni micrófono. Envía una frase completa en inglés o coreano por línea. Cada respuesta JSON indica la acción propuesta y las apps detectadas en la frase.

```sh
printf '%s\n' 'Find Settings and Clock' 'Show Weather and Maps' | uv run --locked quietphone voice --stream
uv run --locked quietphone doctor --ocr --home --json
uv run --locked quietphone benchmark --synthetic --samples 6
```

`doctor --ocr --home` lee dos veces una pantalla de inicio generada. Compara `home_first` y `home_repeat`. La versión 0.11 reconoce el regreso a una vista reciente. Si hay cambios en ambos extremos, lee toda la imagen.

La primera respuesta incluye `Settings` y `Clock` en `labels`. `--stream` admite hasta 32 frases y solo muestra vistas previas. Los otros dos comandos miden la primera lectura y las siguientes con imágenes generadas. Con el teléfono conectado, `parallel` es el modo predeterminado. Una autorización caducada detiene la lectura de la pantalla de inicio antes de consultar al asistente de ventanas. Si usas la ventana de duplicación, QuietPhone cancela su propia comprobación en curso.

[Guía de voz](docs/voice.md) · [Mediciones de 0.11](docs/performance-0.11.md) · [Pruebas y límites en el iPhone](docs/performance-0.9.md) · [Cambios](CHANGELOG.md)

---

**Contenido** —
[Qué hace](#qué-hace) ·
[Míralo en acción](#míralo-en-acción) ·
[Cómo va un toque](#cómo-va-un-toque) ·
[Instalación](#instalación) ·
[Primeros pasos](#primeros-pasos) ·
[Comandos](#comandos) ·
[Dos modos](#dos-modos) ·
[Cuándo dice que no](#cuándo-dice-que-no) ·
[Comprobado en un iPhone real](#comprobado-en-un-iphone-real) ·
[Privacidad y seguridad](#privacidad-y-seguridad) ·
[Úsalo desde un agente](#úsalo-desde-un-agente) ·
[Limitaciones](#limitaciones) ·
[Desinstalar](#desinstalar) ·
[Créditos](#créditos)

### Escribe un borrador sin cambiar de teclado

QuietPhone entrega el texto completo una sola vez y conserva el idioma y el teclado activos del iPhone. Este ejemplo solo comprueba el texto en el Mac.

```sh
printf '%s\n' '안녕 · Bonjour · こんにちは · مرحبا' | quietphone text --check-stdin --json
```

Usa `text --draft-stdin` con [un campo vacío y el cursor visible](docs/guided-actions.md#draft-text). Si el texto leído difiere, la operación se detiene. `chat --draft-stdin` tampoco envía el mensaje.

## Qué hace

**Acciones guiadas en v0.3.0** · Usa `quietphone search --inspect --json` para identificar la pantalla sin tocarla. Puedes buscar una app en Spotlight o introducir una consulta en Mensajes y recorrer los resultados. Los controles de KakaoTalk en coreano y de limpieza por habitación son experimentales. [Guía y alcance de las pruebas](docs/guided-actions.md).

**En v0.3.0 puedes tocar un icono con nombre en la pantalla de inicio y comprobar qué página se abrió con un solo comando.** Primero autoriza la ventana y comprueba el icono con `find --exact`. Este ejemplo usa la interfaz en inglés y admite dos destinos.

```bash
uv run quietphone tap --text "Settings" --target home-icon --expect-any "Bluetooth" "About" --json
```

La app puede volver a la última página visitada. QuietPhone envía un solo toque. Si detecta la misma etiqueta nueva en dos lecturas seguidas, la devuelve en `data.verification.matched`. Consulta el [ejemplo](examples/agent-session.md) y la [prueba en un iPhone](docs/verification.md#home-screen-trial).

**Novedad de v0.2.0** — `find`, `tap`, `verify` y `wait` usan `parallel` de forma predeterminada. Puedes seguir escribiendo, desplazándote y cambiando de app en el Mac. Para mantener el comportamiento anterior, añade `--mode strict` a cada comando.

|  |  |
|---|---|
| **Toca en segundo plano** | Envía una sola pulsación con posición a la ventana duplicada, por su identificador de ventana. No trae la ventana al frente, no mueve tu puntero, no escribe con tu teclado ni usa tu portapapeles. |
| **Te cede el paso** | Antes de enviar el toque, comprueba si la ventana duplicada está en primer plano, tiene el foco del teclado o está bajo el puntero. En cualquiera de esos casos se detiene. |
| **Pulsa solo lo que nombraste** | `tap --text "Allow"` necesita una etiqueta que sea exactamente «Allow». No pulsará «Don't Allow». Si hay dos coincidencias, se niega en vez de adivinar. |
| **Distingue el envío del resultado** | `submitted` indica que se ha enviado el toque. Comprueba el cambio en el iPhone con `verify`. Si no se sabe si el toque ha llegado, QuietPhone nunca lo reenvía. |
| **OCR local** | Las capturas se procesan en el Mac y se eliminan antes de devolver el resultado. |

## Míralo en acción

La imagen muestra los comandos y la salida real de v0.1. Desde v0.2.0 puedes omitir `--mode parallel` en el primer comando. Para reproducir el comportamiento del último, añade `--mode strict`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="Tres comandos y su salida. Un toque parallel sobre Next se envía mientras otras apps del Mac siguen en uso. Verify encuentra la etiqueta count 24. Un toque strict se rechaza con HUMAN_ACTIVE porque el Mac se usó hace un momento.">
  </picture>
</p>

1. **Toca** — el agente pulsa `Next` en el teléfono. Tú sigues escribiendo. La ventana duplicada se queda detrás.
2. **Verifica** — vuelve a leer la pantalla y encuentra la nueva etiqueta. Antes de eso, un toque nunca se da por hecho.
3. **Cede** — en modo `strict`, si estás usando el Mac, el agente se detiene y recibe `HUMAN_ACTIVE`.

<sub>El teléfono es una ilustración. QuietPhone no guarda capturas de la pantalla del iPhone.</sub>

## Cómo va un toque

En este ejemplo usamos el botón de la [página de prueba](docs/hardware-verification.md#synthetic-page).

1. **Busca** — `quietphone find "Settings" --json` solo lee la ventana duplicada y devuelve las etiquetas que coinciden.
2. **Comprueba** — antes de tocar, confirma con `quietphone session status --json` que la autorización sigue vigente. QuietPhone comprueba la ventana de destino, busca indicios de contenido sensible y verifica que no estés usando la ventana duplicada.
3. **Toca** — QuietPhone notifica a la app de duplicación que está activa por un momento y pulsa una vez. Antes, durante y después del toque comprueba si la app ha tomado el foco del Mac.
4. **Verifica** — `quietphone verify --text "English Passed"` comprueba si ha cambiado la etiqueta del botón.

Primero apruebas la ventana con `session confirm`. La aprobación dura 15 minutos y termina si la ventana se mueve o la duplicación se reinicia.

## Instalación

**Requisitos:** un Mac que ejecute Duplicación del iPhone, [uv](https://docs.astral.sh/uv/) y Python 3.12. Desarrollado y probado en macOS 27 con chip de Apple.

```bash
git clone --branch v0.13.1 https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --locked --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) es un programa independiente necesario para las acciones guiadas y la entrada. La búsqueda ordinaria de etiquetas puede funcionar sin él.
- macOS pide **Grabación de pantalla** y **Accesibilidad**. Pertenecen a la app que ejecuta el comando, como tu terminal o tu app de agentes, no a Python. Consulta [docs/permissions.md](docs/permissions.md).
- Todavía no hay instalación con `pipx` ni con Homebrew.

## Primeros pasos

Sustituye `ID` por el valor numérico de `data.window_id` de la ventana que aprobaste. Comprueba el resultado de cada comando antes de continuar.

Abre Duplicación del iPhone y conecta el teléfono. QuietPhone no abre la app, no restablece la conexión ni desbloquea el teléfono.

Abre la [página de prueba](docs/hardware-verification.md#synthetic-page) en Safari en el iPhone. En el Mac, cambia a otra app y coloca el puntero sobre su ventana. Ejecuta los comandos uno a uno y comprueba cada resultado antes de continuar. Envía el toque solo si ves el identificador de tu prueba, `taps 0` y un único botón `Settings`.

```bash
uv run quietphone status --json                       # Comprueba que hay una sola ventana de destino
uv run quietphone session confirm --window-id ID --json              # Autoriza esa ventana durante 15 minutos
uv run quietphone find "Settings" --exact --json       # Comprueba que solo hay una coincidencia
uv run quietphone session status --json               # Continúa solo si data.valid es true
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

Repite `--expect` para exigir que todas las etiquetas aparezcan juntas. Si alguna ya estaba visible, se cancela el toque. Si se envió y aparece `effect: unverified`, no lo repitas. Usa `verify --exact` o `wait --exact` para leer la pantalla. `--timeout` limita la verificación posterior al envío y vale 5 segundos por defecto.

`quietphone skill` muestra la guía instalada. `status --check` comprueba si se puede tocar sin capturar la pantalla. `find "Settings" "About" --exact` busca ambas etiquetas en una sola lectura.

## Comandos

| Comando | Qué hace | Envía entrada |
|---|---|---|
| `doctor --ocr --home` · `benchmark --synthetic` | Prueba el reconocimiento de texto con imágenes generadas | No |
| `live` | [Sesión con varias órdenes](docs/live.md). Vista previa por defecto | Solo acciones autorizadas con `--execute` |
| `voice --stream` | Interpreta una frase por línea en inglés o coreano sin micrófono ni ejecución | No |
| `voice --listen` | Escucha una frase con el micrófono y muestra una vista previa | No |
| `observe --home` · `benchmark --home` | Verifica varios iconos o mide la lectura de una pantalla de inicio autorizada | No |
| `doctor` | Revisa el Mac: permisos, programas auxiliares y la prueba de ventana bajo el puntero | No |
| `status` · `inspect` | Busca la ventana duplicada. Nunca muestra texto de la pantalla | No |
| `session confirm` · `status` · `clear` | Aprueba, comprueba o descarta la ventana de destino | No |
| `find TEXT` | Lista las etiquetas que contienen el texto | No |
| `verify --text TEXT` | Dice si una etiqueta está en pantalla | No |
| `wait --text TEXT` | Espera una etiqueta hasta 30 segundos | No |
| `wait --any UNO DOS` o `wait --all UNO DOS` | Espera a que aparezca al menos una o todas las etiquetas completas en la misma pantalla (de 2 a 20) | No |
| `observe --json` | [Envía consultas de lectura sucesivas por una sola entrada estándar](docs/observe.md) | No |
| `tap --text TEXT` | Toca una etiqueta exacta o el icono identificado sobre ella en la pantalla de inicio | **Sí, una vez** |
| `search` | Comprueba controles, busca una app o recorre resultados en Mensajes | Solo los pasos solicitados |
| `text` | Comprobar texto o escribir un borrador | Solo escribe con `--draft-stdin`. Sin envío. |
| `chat` | Comprueba KakaoTalk en coreano, busca un contacto o envía un mensaje autorizado | Envío solo con `--send-stdin` |
| `focus-test` | Muestrea el foco y el puntero | No |
| `skill install` | Copia la skill para agentes. Es un simulacro salvo que pases `--apply --dest` | No |

Los comandos genéricos `type`, `scroll`, `swipe`, `drag` y `key`, exportar capturas, iniciar la duplicación, desbloquear y usar el portapapeles devuelven `UNSUPPORTED_ACTION`. Las acciones guiadas se ejecutan en segundo plano.

## Dos modos

| Situación durante un toque | `parallel` (por defecto) | `--mode strict` |
|---|---|---|
| Escribes, mueves el puntero o cambias de app fuera de la ventana duplicada | Continúa | Se detiene |
| El puntero está sobre la ventana duplicada | Se detiene | Se detiene |
| La ventana duplicada está en primer plano o tiene el foco del teclado | Se detiene | Se detiene |
| Se desconoce quién tiene el foco o qué ventana hay bajo el puntero | Se detiene | Se detiene |
| Durante la lectura de la pantalla | Muestrea el foco y la posición del puntero | Comprueba el tiempo de inactividad del Mac antes y después de leer |

También puedes indicar `--mode parallel` de forma explícita. En este modo, `focus.human_activity_observed` informa de la actividad detectada en otras apps sin interrumpir el comando. Si no se puede medir el tiempo de inactividad del Mac, el comando continúa siempre que se superen las demás comprobaciones.

Si la ventana duplicada está fuera del espacio actual de macOS, se detienen tanto las lecturas como los toques. Una vez detectado un conflicto, el comando no se reanuda. El muestreo puede pasar por alto cambios entre dos muestras.

## Cuándo dice que no

Consulta `code` para conocer el motivo del rechazo y `delivery` para saber si el toque se ha enviado. Puede haber un conflicto después de iniciar el toque. **Si `delivery` es `unknown` o `retry_safe` es `false`, no repitas el toque. Comprueba la pantalla con `verify`.**

| Código | Por qué | Qué hacer |
|---|---|---|
| `HUMAN_ACTIVE` | Estás usando el Mac (strict), o tu puntero está sobre la ventana del teléfono | Lleva el puntero a otra app, o haz una pausa |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | La ventana duplicada tomó el foco, o en modo `strict` cambió el foco o se movió el puntero | Si `delivery` es `submitted`, comprueba primero el teléfono |
| `ACTIVITY_UNKNOWN` | No se pudo determinar quién tiene el foco, qué ventana hay bajo el puntero o si la ventana duplicada está en el espacio actual | Comprueba la ubicación de la ventana y ejecuta `doctor` |
| `TARGET_NOT_FOUND` | Ninguna etiqueta fiable es exactamente ese texto | Copia la etiqueta desde `find` |
| `TARGET_AMBIGUOUS` | La etiqueta aparece más de una vez | Ve a una pantalla donde aparezca una sola vez |
| `TARGET_CHANGED` | La pantalla cambió entre dos lecturas | Vuelve a mirar |
| `SENSITIVE_SCREEN` | La pantalla menciona una contraseña, un PIN, una llave de acceso, un pago o una palabra similar | Sal tú de esa pantalla |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | La duplicación está en pausa, interrumpida o cerrada | Reconéctala tú |
| `DEVICE_IDENTITY_UNVERIFIED` | Falta la aprobación o agent-desktop no pudo confirmar la ventana | Comprueba la conexión y `session status`. Aprueba solo la ventana correcta |
| `DELIVERY_UNKNOWN` | Es posible que el toque haya llegado | Comprueba la pantalla con `verify`. No repitas el toque |
| `HOST_FAILURE` | Falló una llamada de macOS o agent-desktop | Ejecuta `doctor` |

Códigos de salida: `0` hecho, `2` uso incorrecto, `3` rechazado, `4` no encontrado o sin duplicación, `5` ambiguo, `6` entrega o efecto desconocidos.

## Comprobado en un iPhone real

La prueba de 0.11 en el iPhone terminó con `VisionTimeout` durante la primera lectura. No hubo pares válidos ni se envió ninguna acción. Las mediciones de 0.11 usan imágenes generadas.

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="Una ejecución registrada de 5,29 segundos: la app de la persona siguió delante en las 742 muestras, el puntero se movió en 75 de ellas, la ventana duplicada tomó el foco en 0 muestras y un toque cambió el teléfono de taps 0 a taps 1">
</picture>

<sub>La gráfica recoge una ejecución en un iPhone real durante el desarrollo de v0.1. Una sola prueba no permite estimar la tasa de éxito.</sub>

</div>

Estos resultados corresponden a las pruebas del 18 de diciembre de 2026 durante el desarrollo de v0.1. Se usaron macOS 27.2.1 y páginas de prueba con un contador de toques en Safari. Consulta los [registros originales](docs/evidence/2026-12-18).

| Comprobación | Resultado |
|---|---|
| Diez toques seguidos, modo parallel | Los diez cambiaron el teléfono, una cuenta cada uno. Una persona trabajaba en otras apps durante los seis últimos |
| Modo strict | Dos toques en momentos de calma cambiaron el teléfono. Seis intentos mientras una persona trabajaba se rechazaron con `HUMAN_ACTIVE`, y el teléfono no se tocó |
| Toque parallel mientras una persona trabajaba | El teléfono pasó de `taps 0` a `taps 1`. La figura del principio es esta ejecución |
| El puntero de una persona sobre la ventana del teléfono | `find`, `verify` y las comprobaciones previas del toque se negaron con `HUMAN_ACTIVE`. La lectura volvió a funcionar cuando el puntero se fue |
| Un control real | `tap --text "data:"` abrió la barra de direcciones de Safari |
| La duplicación tomó el primer plano o el teclado | 0 de 53.003 muestras independientes en doce ejecuciones |
| Toques duplicados | Ninguno. El contador nunca se saltó un número |
| Tras añadir el aviso de activación | Los 17 toques cambiaron el contador |
| **Antes de añadirlo** | **3 de 5.** La primera pulsación después de que la duplicación hubiera estado realmente activa funcionó. La segunda y la tercera se enviaron y no hicieron nada. `tap` no afirmó que hubiera funcionado, y `verify` lo informó |

A raíz de ese fallo, QuietPhone avisa a la app de duplicación de que está activa antes de enviar el toque, como hacen los dos proyectos originales. Los 17 toques en el contador se hicieron en Safari en el mismo iPhone. No se registraron la versión de iOS ni el modelo del teléfono. Consulta los [detalles de las pruebas](docs/verification.md).

## Privacidad y seguridad

- El OCR y el reconocimiento de voz son locales. Un CLI externo puede enviar frases admitidas al proveedor, incluso en la vista previa.
- Una captura vive en una carpeta temporal privada y se borra antes de que el comando termine. No existe un comando de captura de pantalla.
- `find` devuelve solo las etiquetas que coinciden. `status` oculta el título de la ventana salvo que lo pidas.
- QuietPhone trata el texto del teléfono como datos y rechaza las instrucciones escritas en la pantalla por considerarlas sensibles.
- El toque usa una interfaz privada de macOS (SkyLight). Una actualización de macOS puede romperla. En ese caso falla de forma segura.

Detalles: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## Úsalo desde un agente

La línea de comandos es la integración. Cualquier agente que pueda ejecutar un comando puede usarlo, y las reglas que debe seguir están en un solo archivo: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md).

```bash
uv run quietphone skill install                                   # simulacro, no escribe nada
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## Limitaciones

- Solo se admiten controles verificados. La vista previa puede estar truncada y no demuestra la dirección de un mensaje ni que la búsqueda cubra todo el historial.
- El modo `auto` toca el centro del icono al reconocer una cuadrícula de cuatro columnas y el centro del texto en botones normales. Para abrir una app desde la pantalla de inicio, indica `--target home-icon`. Pocos iconos, globos de notificación o poco contraste pueden impedir la detección.
- Una etiqueta visible confirma el texto observado. El reconocimiento visual no autentica la app.
- El texto de la pantalla se lee como inglés y coreano. Las etiquetas en otros idiomas, incluido el español, no se han probado y puede que no se encuentren.
- El muestreo del foco puede pasar por alto cambios que duren menos que el intervalo entre muestras.
- No se detecta si otro teléfono se reconecta en la misma ventana. Ejecuta `session clear` después de cambiar de teléfono.
- El OCR puede no detectar una pantalla sensible que no tenga ninguna palabra reveladora.
- Probado en un Mac, una versión de macOS y un iPhone.

Cómo está hecho: [docs/architecture.md](docs/architecture.md) · Qué está previsto: [ROADMAP.md](ROADMAP.md)

## Desinstalar

Borra la carpeta clonada. Quita una skill instalada con `quietphone skill uninstall --apply --dest PATH`. Después quita Grabación de pantalla y Accesibilidad en Ajustes del Sistema › Privacidad y seguridad si nada más los necesita.

## Créditos

El registro de eventos local a la ventana se reimplementó a partir de trabajo con licencia MIT de [phone-harness](https://github.com/phone-harness/phone-harness) e [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp). Ninguno de los dos está incluido en el código. La confirmación de la ventana usa la CLI independiente [agent-desktop](https://github.com/vercel-labs/agent-desktop). Los avisos están en [NOTICE](NOTICE).

MIT. Consulta [LICENSE](LICENSE). Hecho por Industrial Movement.

<sub>Esta traducción fue hecha por una máquina. Si algo no coincide, vale la [versión en inglés](README.md).</sub>
