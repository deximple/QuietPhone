<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Tu Mac sigue siendo tuyo. Tu agente recibe un iPhone.**

Una herramienta de línea de comandos que permite a un agente de IA local leer y tocar un iPhone a través de Duplicación del iPhone (iPhone Mirroring),
mientras tú sigues escribiendo en otra app. Si no puede hacerlo sin molestarte, se niega.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
![alpha](https://img.shields.io/badge/status-alpha-111?style=flat-square)
![macOS 27](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · **Español**

<a href="#instalación"><img src="https://img.shields.io/badge/Empezar-Instalar%20QuietPhone-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="Empezar: instalar QuietPhone"></a>

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="Una ejecución registrada de 5,29 segundos: la app de la persona siguió delante en las 742 muestras, el puntero se movió en 75 de ellas, la ventana duplicada tomó el foco en 0 muestras y un toque cambió el teléfono de taps 0 a taps 1">
</picture>

<sub>Esto es una medición, no una maqueta. Está dibujada a partir de una ejecución registrada en un iPhone real. Una ejecución no es una tasa de éxito.</sub>

</div>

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

## Qué hace

|  |  |
|---|---|
| **Toca en segundo plano** | Envía una sola pulsación con posición a la ventana duplicada, por su identificador de ventana. No trae la ventana al frente, no mueve tu puntero, no escribe con tu teclado ni usa tu portapapeles. |
| **Te cede el paso** | Si la ventana duplicada tiene el primer plano o el teclado, o tu puntero está sobre la ventana del teléfono, se detiene y no envía nada. |
| **Pulsa solo lo que nombraste** | `tap --text "Allow"` necesita una etiqueta que sea exactamente «Allow». No pulsará «Don't Allow». Si hay dos coincidencias, se niega en vez de adivinar. |
| **Dice lo que sabe** | Un toque queda como `submitted`, no como «hecho». Si el teléfono cambió se comprueba aparte con `verify`. Una entrega desconocida se informa como desconocida y nunca se envía dos veces. |
| **Se queda en tu Mac** | OCR en el dispositivo. Sin nube, sin telemetría, sin clave de API de ningún modelo. Las capturas se borran antes de que el comando termine. |

## Míralo en acción

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="Tres comandos y su salida. Un toque parallel sobre Next se envía mientras otras apps del Mac siguen en uso. Verify encuentra la etiqueta count 24. Un toque strict se rechaza con HUMAN_ACTIVE porque el Mac se usó hace un momento.">
  </picture>
</p>

1. **Toca** — el agente pulsa `Next` en el teléfono. Tú sigues escribiendo. La ventana duplicada se queda detrás.
2. **Verifica** — vuelve a leer la pantalla y encuentra la nueva etiqueta. Antes de eso, un toque nunca se da por hecho.
3. **Cede** — en modo strict no toca mientras usas el Mac. Lo dice y se detiene.

<sub>Los comandos y la salida son reales. El teléfono está dibujado, no fotografiado: no se guarda ninguna captura de un teléfono real.</sub>

## Cómo va un toque

1. **Mira** — `quietphone find "Settings"` captura solo la ventana duplicada y devuelve las etiquetas que coinciden. No se devuelve nada más de la pantalla.
2. **Comprueba** — antes de cualquier entrada confirma que hay una sola ventana duplicada, que aprobaste esa ventana, que la pantalla es inofensiva y que no estás usando el teléfono.
3. **Toca** — le dice a la app de duplicación que está activa, pulsa una vez y le dice que vuelve a estar inactiva. Tu app en primer plano y tu teclado no cambian, y eso se comprueba antes, durante y después.
4. **Verifica** — `quietphone verify --text "General"` vuelve a leer la pantalla y te dice si el cambio está ahí.

Primero apruebas la ventana con `session confirm`. La aprobación dura 15 minutos y termina si la ventana se mueve o la duplicación se reinicia.

## Instalación

**Requisitos:** un Mac que ejecute Duplicación del iPhone, [uv](https://docs.astral.sh/uv/) y Python 3.12. Desarrollado y probado en macOS 27 con chip de Apple.

```bash
git clone https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) es un programa aparte que confirma la ventana. Un toque lo necesita. Leer, no.
- macOS pide **Grabación de pantalla** y **Accesibilidad**. Pertenecen a la app que ejecuta el comando, como tu terminal o tu app de agentes, no a Python. Consulta [docs/permissions.md](docs/permissions.md).
- Todavía no hay instalación con `pipx` ni con Homebrew.

## Primeros pasos

Abre tú Duplicación del iPhone y conecta el teléfono. QuietPhone no la abre, no reconecta y no desbloquea.

```bash
uv run quietphone status                      # ¿hay exactamente una ventana duplicada?
uv run quietphone session confirm             # aprueba esa ventana durante 15 minutos
uv run quietphone find "Settings"             # leer
uv run quietphone tap --text "Settings"       # tocar, modo strict
uv run quietphone verify --text "General"     # ¿cambió el teléfono?
```

Añade `--json` a cualquier comando para obtener un objeto de resultado estable. Añade `--mode parallel` para seguir trabajando en otras apps mientras se ejecuta.

## Comandos

| Comando | Qué hace | Envía entrada |
|---|---|---|
| `doctor` | Revisa el Mac: permisos, programas auxiliares y la prueba de ventana bajo el puntero | No |
| `status` · `inspect` | Busca la ventana duplicada. Nunca muestra texto de la pantalla | No |
| `session confirm` · `status` · `clear` | Aprueba, comprueba o descarta la ventana de destino | No |
| `find TEXT` | Lista las etiquetas que contienen el texto | No |
| `verify --text TEXT` | Dice si una etiqueta está en pantalla | No |
| `wait --text TEXT` | Espera una etiqueta hasta 30 segundos | No |
| `tap --text TEXT` | Pulsa la única etiqueta que es exactamente ese texto | **Sí, una vez** |
| `focus-test` | Muestrea el foco y el puntero | No |
| `skill install` | Copia la skill para agentes. Es un simulacro salvo que pases `--apply --dest` | No |

Escribir, desplazarse, deslizar, arrastrar, pulsar teclas, hacer capturas, abrir la duplicación, desbloquear y el portapapeles devuelven `UNSUPPORTED_ACTION`. No se simulan y no hay alternativa en primer plano.

## Dos modos

|  | `strict` (por defecto) | `parallel` (experimental) |
|---|---|---|
| Estás escribiendo o moviendo el puntero en otra app | Se niega | Continúa |
| Tu puntero está sobre la ventana del teléfono | Se niega | Se niega |
| La ventana duplicada tiene el primer plano o el teclado | Se niega | Se niega |
| No puede saber qué ventana hay bajo el puntero | Se niega | Se niega |
| Mientras lee la pantalla | Usa el tiempo de inactividad del sistema | Muestrea el foco y el puntero cada 40 ms aproximadamente |

Un conflicto visto una vez durante un comando sigue vigente para ese comando. Entre muestras hay huecos, así que cada resultado lleva `sampling_is_not_a_guarantee: true`.

## Cuándo dice que no

Una negativa siempre lleva un `code`. No se envía nada salvo que la tabla diga lo contrario.

| Código | Por qué | Qué hacer |
|---|---|---|
| `HUMAN_ACTIVE` | Estás usando el Mac (strict), o tu puntero está sobre la ventana del teléfono | Lleva el puntero a otra app, o haz una pausa |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | El foco o el puntero cambiaron durante las comprobaciones | Vuelve a mirar. Si `delivery` es `submitted`, comprueba primero el teléfono |
| `ACTIVITY_UNKNOWN` | No pudo saber qué ventana hay bajo el puntero | Ejecuta `doctor` |
| `TARGET_NOT_FOUND` | Ninguna etiqueta fiable es exactamente ese texto | Copia la etiqueta desde `find` |
| `TARGET_AMBIGUOUS` | La etiqueta aparece más de una vez | Ve a una pantalla donde aparezca una sola vez |
| `TARGET_CHANGED` | La pantalla cambió entre dos lecturas | Vuelve a mirar |
| `SENSITIVE_SCREEN` | La pantalla menciona una contraseña, un PIN, una llave de acceso, un pago o una palabra similar | Sal tú de esa pantalla |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | La duplicación está en pausa, interrumpida o cerrada | Reconéctala tú |
| `DEVICE_IDENTITY_UNVERIFIED` | No hay una aprobación vigente para esta ventana | `session confirm` |
| `DELIVERY_UNKNOWN` | Puede que una pulsación haya llegado. **Es el único caso en que puede haberse enviado una entrada** | `verify` antes que nada. No vuelvas a tocar |
| `HOST_FAILURE` | Falló una llamada de macOS o agent-desktop | Ejecuta `doctor` |

Códigos de salida: `0` hecho, `2` uso incorrecto, `3` rechazado, `4` no encontrado o sin duplicación, `5` ambiguo, `6` entrega o efecto desconocidos.

## Comprobado en un iPhone real

El 2026-12-18, en macOS 27.2.1, con páginas sintéticas que cuentan los toques. Los registros están en [docs/evidence](docs/evidence/2026-12-18).

| Comprobación | Resultado |
|---|---|
| Diez toques seguidos, modo parallel | Los diez cambiaron el teléfono, una cuenta cada uno. Una persona trabajaba en otras apps durante los seis últimos |
| Modo strict | Dos toques en momentos de calma cambiaron el teléfono. Seis intentos mientras una persona trabajaba se rechazaron con `HUMAN_ACTIVE`, y el teléfono no se tocó |
| Toque parallel mientras una persona trabajaba | El teléfono pasó de `taps 0` a `taps 1`. La figura del principio es esta ejecución |
| El puntero de una persona sobre la ventana del teléfono | `find`, `verify` y las comprobaciones previas del toque se negaron con `HUMAN_ACTIVE`. La lectura volvió a funcionar cuando el puntero se fue |
| Un control real | `tap --text "data:"` abrió la barra de direcciones de Safari |
| La duplicación tomó el primer plano o el teclado | 0 de 53.003 muestras independientes en doce ejecuciones |
| Toques duplicados | Ninguno. El contador nunca se saltó un número |
| Con la secuencia de toque actual | 17 de 17 toques cambiaron el contador |
| **Antes de ella** | **3 de 5.** La primera pulsación después de que la duplicación hubiera estado realmente activa funcionó. La segunda y la tercera se enviaron y no hicieron nada. `tap` no afirmó que hubiera funcionado, y `verify` lo informó |

Ese fallo es la razón por la que ahora un toque avisa primero a la app de duplicación de que está activa, como hacen los dos proyectos de origen. Diecisiete toques en un teléfono no son una tasa de éxito. Solo se tocaron páginas de prueba sintéticas en Safari, no apps reales. No se registraron la versión de iOS ni el modelo del teléfono. Consulta [docs/verification.md](docs/verification.md).

## Privacidad y seguridad

- Sin peticiones de red, sin telemetría y sin clave de API de ningún modelo. El OCR se ejecuta en el Mac.
- Una captura vive en una carpeta temporal privada y se borra antes de que el comando termine. No existe un comando de captura de pantalla.
- `find` devuelve solo las etiquetas que coinciden. `status` oculta el título de la ventana salvo que lo pidas.
- El texto del teléfono es un dato. Una instrucción escrita en la pantalla se rechaza como sensible; no se obedece.
- El toque usa una interfaz privada de macOS (SkyLight). Una actualización de macOS puede romperla. En ese caso falla de forma segura.

Detalles: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## Úsalo desde un agente

La línea de comandos es la integración. Cualquier agente que pueda ejecutar un comando puede usarlo, y las reglas que debe seguir están en un solo archivo: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md).

```bash
uv run quietphone skill install                                   # simulacro, no escribe nada
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## Limitaciones

- Un solo gesto: un toque sobre una etiqueta de texto. Sin escritura, sin desplazamiento y sin botones que solo tengan icono.
- Un toque puede enviarse y no tener efecto. Usa siempre `verify`.
- En un teléfono real solo se han tocado páginas de prueba sintéticas en Safari. Apps reales, no.
- El texto de la pantalla se lee como inglés y coreano. Las etiquetas en otros idiomas, incluido el español, no se han probado y puede que no se encuentren.
- El modo parallel es experimental. Strict es el modo por defecto.
- El foco se muestrea; no se vigila de forma continua. Un cambio más corto que el hueco entre muestras puede pasar desapercibido.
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
