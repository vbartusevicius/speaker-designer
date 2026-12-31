# Troubleshooting

Search this page for the words in your error message.

- [It does not start](#it-does-not-start)
- [My data is gone](#my-data-is-gone)
- [The app shows an error](#the-app-shows-an-error)
- [Results look wrong](#results-look-wrong)
- [Prices or drivers are missing](#prices-or-drivers-are-missing)
- [Still stuck](#still-stuck)

## It does not start

| You see | Reason | Do this |
|---|---|---|
| `no matching manifest for linux/arm64` | Versions before `2026.12.31.2053` are for Intel/AMD only | Use a newer version: `docker pull valentas/speaker-designer:latest`. To run an old one, add `--platform linux/amd64` to `docker run` (slower). |
| `port is already allocated` | Another program uses port 8000 | With `docker run`: use `-p 8080:8000`. With Compose: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml`. Then open `http://localhost:8080` |
| `Cannot connect to the Docker daemon` | Docker is not running | Start Docker and try again |
| The page does not open | The app is still starting, or it stopped | Wait 10 seconds. Then read the messages: in the same terminal after `docker run`, or with `docker compose logs` |
| Your code change does not show | The code is copied into the image | `docker compose up -d --build` |

Check that the app is alive: `curl localhost:8000/api/health` must print `{"ok":true}`.

## My data is gone

| What | Where it lives | How to keep it |
|---|---|---|
| Projects | In your browser | Press **Save** to download a file |
| Own drivers, measurements, prices | `/srv/userdata` in the container | Start with `-v "$PWD/userdata:/srv/userdata"`, or use Docker Compose |

Without the `-v` part, your drivers and measurements are deleted when the container stops.

If you did use `-v`, you may have started from another folder: `$PWD` is the folder you are in. Start again from the folder that contains the old `userdata`.

## The app shows an error

| Message | Reason | Do this |
|---|---|---|
| `This public instance is read-only` | The server does not allow changes | [Run your own copy](../README.md#start-it) |
| `unknown driver` | The project uses a driver that this copy does not have | [Add the driver](how-to.md#add-your-own-driver) or choose another |
| `Drivers do not fit on the baffle` | The front is too small | Make the cabinet bigger, or pick smaller or fewer drivers |
| `Port … is longer than the … available` | The port does not fit in the box | Tune higher (drag **fb** right), use a smaller port, or a deeper box |
| `Port air speed … exceeds …` | The port is too small for this power, and will be heard | Use a larger or flared port, or lower **Power** |
| `A slot port can only go on the front baffle` | Rear and bottom slots cannot be cut | Choose a round port, or move the slot to the front |
| `DSP files need an active crossover` | The design is passive | Set the amplifier to **DSP + 6 ch** |
| `Passive crossover PCB applies when …` | The design is active | Set the amplifier to **Stereo amp** |
| `This crossover PCB cannot be routed safely` | The parts do not fit without a short circuit | Choose **Per Driver** boards, or the plywood board |
| `A BEM calculation is already running` | The server does one at a time | Try again in 2 to 4 minutes |
| `This cabinet is too large for the BEM check` | It would need too much memory | Use the normal result |
| `need at least 10 data lines` | The file has too few points, or is not plain text | Export as text: `frequency value phase` |
| `… must be between … and …` | A value is outside the safe range | Use a value inside the range |

## Results look wrong

| You see | Likely reason |
|---|---|
| Real bass is stronger than the curve | Normal. The simulation has no room, and rooms add bass. |
| Crossover levels are far off after an upload | The file is not at 2.83 V and 1 m. Read the check under the upload button. |
| **XO manual** is shown | You set the crossover by hand. Press **XO** to tune it again. |
| "The BEM result is out of date" | You moved something. Run **BEM** again. |
| The built speaker differs from the design | See [Accuracy](how-it-works.md#accuracy), then [measure it](how-to.md#use-your-own-measurements) |

## Prices or drivers are missing

- **A driver never appears in Recommended:** it has no saved price. Open **Drivers** and press **Check €** on it.
- **Fetch EU prices changes little:** it refreshes only drivers that already have a price.
- **`could not extract price/stock from shop page`:** the shop changed its page or removed the driver. Please [report it](https://github.com/vbartusevicius/speaker-designer/issues).

## Still stuck

Open an [issue](https://github.com/vbartusevicius/speaker-designer/issues) with:

1. What you did and what you expected.
2. The full error message, or a screenshot.
3. Your project file (**Save** button), plus any driver or measurement of your own that it uses.
4. The last messages of the server.
