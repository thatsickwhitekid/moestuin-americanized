# Home Garden for Home Assistant

Home Garden brings your vegetable garden into Home Assistant: a planting and harvest calendar, local weather and frost alerts, a plant guide, and a place to track what you grow.

![Home Garden dashboard with weather, tasks, and plants](docs/my-garden.png)

## Features

- Track beds, crops, seed stock, planting and harvests.
- Browse the plant guide or plan indoor trays of microgreens.
- Check local weather, seasonal tasks, and planting windows.
- Use the **Home Garden** sidebar or add the `custom:moestuin-card` dashboard card.
- Configure optional reminders, Assist, and AI features in Home Assistant.

## U.S. planting calendars

Choose from ten U.S. regional profiles, or let Home Garden estimate a region from your garden location. If it cannot match the location, it uses a Midwest/interior Northeast reference, not a local schedule. In frost-based regions, enter your local last spring frost and first fall frost as `MM-DD` to adjust planting windows. An optional USDA hardiness zone (`1a`–`13b`) records winter hardiness only; it does not set planting dates. The warm-region profiles use regional Extension tables instead of frost offsets.

Schedules cover selected crops and actions, not every plant in the guide. Check the [regional tables](docs/planting-schedules/en.md) and [sources and coverage notes](docs/planting-schedules/us.md), and check your local Extension guidance before planting. Home Garden displays U.S. customary measurements when Home Assistant uses U.S. customary units, without changing stored values.

## Installation

Use Home Assistant 2026.11 or newer with GitHub connected in the Marketplace. In **Settings → Marketplace → Add from link**, enter `https://github.com/thatsickwhitekid/moestuin-americanized`. Then find **Home Garden** and install it once a release is available. Add the integration under **Settings → Devices & services** and confirm your garden location and weather entity.

This fork retains the `moestuin` integration domain for compatibility. Do not install it alongside upstream Moestuin on the same Home Assistant instance; they use the same integration files.

## Privacy and license

AI and plant sharing are optional; review the integration settings before enabling them. Home Assistant configuration and garden records do not belong in this repository.

Home Garden is an MIT-licensed fork of [Moestuin](https://github.com/dominiquedecaluwe2328/moestuin-ha). See [LICENSE](LICENSE) for the original copyright and license notice.
