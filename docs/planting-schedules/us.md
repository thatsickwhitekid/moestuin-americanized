# U.S. planting schedules

Choose a **U.S. planting region** for estimates of when to start seeds, direct sow, transplant and harvest. Automatic selection estimates a region from Home Assistant's garden location; it uses nearby city profiles and, near the Home Assistant home location, its elevation. It checks whether the location falls within the simplified Census boundary and uses the Midwest/interior Northeast reference if automatic selection is unavailable. This fallback is a reference, not a diagnosis of the garden's climate. Coastal, high-elevation and border gardens in particular may need a manual region.

**USDA plant hardiness is separate.** Enter an optional half-zone `1a`–`13b` from the [USDA Plant Hardiness Zone Map](https://planthardiness.ars.usda.gov/). The map reflects the 30-year average annual extreme minimum winter temperature and helps with choosing perennial plants; it doesn't show when annual vegetables can be planted. Moestuin reports the supplied hardiness zone but doesn't infer frost dates from it or claim cultivar winter survival.

## Freeze-based regions

Enter the locally recommended **last spring frost** and **first fall frost** as `MM-DD` (e.g. `05-15` and `10-01`). Either date can be supplied independently. Check your county Cooperative Extension or the [NOAA/NCEI U.S. Climate Normals](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals). Verify the temperature threshold and risk level when looking up normals. Blank or invalid saved values use the regional reference, not a live weather forecast. When one override is supplied, it must still leave spring before fall when paired with the regional reference.

The reference dates are the 1991–2020 NCEI 32 °F, 10%-risk spring and fall thresholds (`ANN-TMIN-PRBLST-T32FP10` and `ANN-TMIN-PRBFST-T32FP10`). A later spring freeze or an earlier fall freeze is still possible.

| Planting region | Representative station | Last spring / first fall |
| --- | --- | --- |
| Pacific Northwest lowlands (`temperate`) | [Portland International, OR](https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/access/USW00024229.csv) | Apr 1 / Oct 29 |
| Midwest / interior Northeast (`continental`) | [Minneapolis–St. Paul International, MN](https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/access/USW00014922.csv) | May 7 / Oct 1 |
| Intermountain / high elevation (`cool`) | [Denver Stapleton, CO](https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/access/USW00023062.csv) | May 16 / Sep 25 |
| Far North / very short season (`nordic`) | [Fairbanks International, AK](https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/access/USW00026411.csv) | May 26 / Aug 29 |
| Inland Southeast (`mild`) | [Atlanta Hartsfield International, GA](https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/access/USW00013874.csv) | Apr 4 / Nov 4 |

The frost-relative timings are approximate planting windows informed by [University of Minnesota Extension vegetable garden guidance](https://extension.umn.edu/garden-and-home/yard-and-garden/gardening-in-minnesota/planting-the-vegetable-garden) and [UC Cooperative Extension's cool-, tender- and very tender crop categories](https://ucanr.edu/site/uc-master-gardener-program-san-diego-county/article/vegetable-garden-planting-guide-san-diego). They account for crop-specific time to maturity, fall succession where supported, and advance indoor sowing. For example, peas can be direct sown before the last spring freeze; tomato transplants require a warmer period and enough time to produce before the first fall freeze. The strawberry harvest estimate is for an established [June-bearing type](https://extension.umn.edu/gardening-minnesota/growing-strawberries-home-garden). These rules are gardening estimates, not exact cultivar-specific schedules.

## Regions based on Extension planting tables

Heat, wet/dry season, elevation and crop choice can matter more than frost in these regions. Select a practice-appropriate regional profile; the optional frost dates do **not** modify these regional tables.

| Planting region | Reference |
| --- | --- |
| Central Florida / mild Gulf Coast (`warm`) | [UF/IFAS Florida Vegetable Gardening Guide, Central Florida column](https://ask.ifas.ufl.edu/publication/VH021) |
| South Florida lowlands (`tropical`) | [UF/IFAS Florida Vegetable Gardening Guide, South Florida column](https://ask.ifas.ufl.edu/publication/VH021) |
| Southwest low desert (`desert`) | [University of Arizona Cooperative Extension, Maricopa County](https://extension.arizona.edu/sites/default/files/2024-08/az1005-2018.pdf) |
| Coastal Southern California (`pacific_south`) | [UC Cooperative Extension, coastal San Diego column](https://ucanr.edu/site/uc-master-gardener-program-san-diego-county/article/vegetable-garden-planting-guide-san-diego) |
| Hawaii low elevations (`hawaii`) | [UH CTAHR Home Vegetable Gardening](https://ctahr.hawaii.edu/oc/freepubs/pdf/B-91.pdf), [tomato production](https://ctahr.hawaii.edu/oc/freepubs/pdf/RES-141.pdf) and [lettuce production](https://ctahr.hawaii.edu/oc/freepubs/pdf/res-164.pdf) |

Some windows cover only part of the month. Consult the source for exact windows, a local guide for subregional differences, seed packets for cultivar-specific timing, and the forecast and soil temperature before planting. Harvest windows are indicative; a blank action means that there isn't a supported schedule for it, not that the plant is impossible to grow. The dictionary remains available for crops without planting dates. Greenhouse and cold-frame guidance remains a separate approximation.

Automatic location masking uses the public U.S. Census Bureau [2024 state cartographic boundary file, 1:20 million](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html), packaged for offline use. The mask is deliberately approximate and may omit small islands; no coordinates are sent to an external service. The old planting tables for other regions are historical references and no longer used by the integration.
