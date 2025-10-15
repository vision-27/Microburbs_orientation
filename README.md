# Property Orientation Analysis (Microburbs)
## Project Overview

This project analyzes residential property orientation using cadastral parcel geometries and road data in Sydney’s Lower North Shore. It calculates the likely house facing direction from parcel longest edge bearings, validates with nearby road alignments, and matches orientation data to property transactions.

The analysis reveals orientation patterns that influence property value—north-facing homes typically command a 20-25% premium in Australia—helping investors make informed decisions.

## Features

- Loads and processes spatial datasets: cadastre, roads, GNAF property points, and transaction records
- Calculates parcel longest-edge bearing and infers house facing direction (perpendicular to frontage)
- Finds nearest roads and their bearing to validate parcel orientation assumptions
- Matches properties from transaction data to parcels for enriched insights
- Generates CSV output files with detailed orientation metrics
- Produces color-coded orientation maps and statistical charts for intuitive investor-friendly visualization

## Installation

Requires Python 3.8+ and the following packages:

```
pip install geopandas pandas shapely matplotlib numpy
```

## Usage

Run `main()` in the provided script to execute the full analysis pipeline:

- Loads spatial and transaction data
- Calculates parcel and house orientation
- Matches transaction properties
- Saves outputs: `parcel_orientations.csv`, `properties_with_orientation.csv`, `orientation_map.png`, `orientation_statistics.png`

<img width="3093" height="2779" alt="image" src="https://github.com/user-attachments/assets/fe3982f1-12ff-42e5-9c3c-394a89d0162c" />


## Assumptions and Limitations

- Longest parcel edge represents street frontage; houses face perpendicular to frontage
- Parcel geometry is a proxy for building orientation; actual building footprints are not used
- Analysis is best suited to regular residential lots near roads; corner blocks and irregular parcels may have reduced accuracy
- No topographic or shading effects are modeled

## Validation Recommendations

- Manually verify orientations for subsets using satellite and street view imagery
- Cross-check against property listings specifying aspect
- Use road alignment consistency as a confidence indicator

## Future Improvements

- Incorporate building footprint data from OpenStreetMap or cadastral building layers
- Add slope and solar path analysis for more accurate orientation value
- Implement confidence scoring for parcel regularity and road adjacency
- Develop an interactive dashboard for investors to explore orientation by suburb

***

This project equips Australian residential property investors with geospatial insights into home orientations that materially impact property value and living quality.


