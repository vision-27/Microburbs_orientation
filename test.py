import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import warnings
warnings.filterwarnings('ignore')

def load_data():
    """Load all geospatial datasets"""
    print("Loading geospatial data...")
    print("="*80)
    
    # Load cadastre
    cadastre = gpd.read_file('cadastre.gpkg')
    print(f"✓ Cadastre: {len(cadastre)} parcels")
    print(f"  CRS: {cadastre.crs}")
    print(f"  Bounds: {cadastre.total_bounds}")
    
    # Load roads
    roads = gpd.read_file('roads.gpkg')
    print(f"✓ Roads: {len(roads)} segments")
    print(f"  CRS: {roads.crs}")
    
    # Load GNAF
    gnaf = pd.read_parquet('gnaf_prop.parquet')
    print(f"✓ GNAF: {len(gnaf)} properties")
    
    # Load transactions
    transactions = pd.read_parquet('transactions.parquet')
    print(f"✓ Transactions: {len(transactions)} records")
    
    # Convert to projected CRS for accurate measurements
    target_crs = 'EPSG:7856'  # GDA2020 MGA Zone 56
    
    if cadastre.crs.is_geographic:
        print(f"\nConverting to {target_crs}...")
        cadastre = cadastre.to_crs(target_crs)
        roads = roads.to_crs(target_crs)
    
    print("="*80 + "\n")
    return cadastre, roads, gnaf, transactions

def calculate_parcel_orientation(geometry):
    """
    Calculate orientation of a cadastral parcel.
    Returns bearing of longest edge (typically street frontage).
    """
    if geometry is None or geometry.is_empty:
        return None
    
    # Handle MultiPolygon
    if geometry.geom_type == 'MultiPolygon':
        polygons = list(geometry.geoms)
        polygon = max(polygons, key=lambda p: p.area)
    else:
        polygon = geometry
    
    # Get exterior coordinates
    coords = list(polygon.exterior.coords)
    
    # Find longest edge
    max_length = 0
    longest_edge = None
    
    for i in range(len(coords) - 1):
        p1 = coords[i]
        p2 = coords[i + 1]
        length = np.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)
        
        if length > max_length:
            max_length = length
            longest_edge = (p1, p2)
    
    if longest_edge is None:
        return None, None
    
    # Calculate bearing
    dx = longest_edge[1][0] - longest_edge[0][0]
    dy = longest_edge[1][1] - longest_edge[0][1]
    
    bearing = np.degrees(np.arctan2(dx, dy))
    if bearing < 0:
        bearing += 360
    
    return bearing, max_length

def calculate_road_orientation(road_geometry):
    """Calculate bearing of a road segment"""
    if road_geometry.geom_type == 'LineString':
        coords = list(road_geometry.coords)
        if len(coords) >= 2:
            p1 = coords[0]
            p2 = coords[-1]
            
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            
            bearing = np.degrees(np.arctan2(dx, dy))
            if bearing < 0:
                bearing += 360
            
            return bearing
    elif road_geometry.geom_type == 'MultiLineString':
        lines = list(road_geometry.geoms)
        longest = max(lines, key=lambda l: l.length)
        return calculate_road_orientation(longest)
    
    return None

def bearing_to_direction(bearing):
    """Convert bearing to 8-point compass direction"""
    if bearing is None:
        return "Unknown"
    
    directions = [
        (0, 22.5, "N"), (22.5, 67.5, "NE"), (67.5, 112.5, "E"),
        (112.5, 157.5, "SE"), (157.5, 202.5, "S"), (202.5, 247.5, "SW"),
        (247.5, 292.5, "W"), (292.5, 337.5, "NW"), (337.5, 360, "N")
    ]
    
    for start, end, direction in directions:
        if start <= bearing < end:
            return direction
    return "N"

def analyze_property_orientation(parcel, roads, parcel_idx=None):
    """
    Analyze orientation for a single cadastral parcel.
    Uses both parcel shape and nearest road alignment.
    """
    
    # Calculate parcel orientation from geometry
    parcel_bearing, frontage_length = calculate_parcel_orientation(parcel.geometry)
    
    # Find nearest road
    parcel_centroid = parcel.geometry.centroid
    roads_copy = roads.copy()
    roads_copy['distance'] = roads_copy.geometry.distance(parcel_centroid)
    
    nearest_roads = roads_copy[roads_copy['distance'] <= 100].sort_values('distance')
    
    road_bearing = None
    road_distance = None
    
    if len(nearest_roads) > 0:
        nearest_road = nearest_roads.iloc[0]
        road_distance = nearest_road['distance']
        road_bearing = calculate_road_orientation(nearest_road.geometry)
    
    # Determine likely house orientation
    # Assumption: house faces perpendicular to longest edge (street frontage)
    if parcel_bearing is not None:
        # House typically faces perpendicular to frontage
        house_facing_bearing = (parcel_bearing + 90) % 360
        
        # Living areas typically at rear (opposite to street)
        rear_bearing = (house_facing_bearing + 180) % 360
    else:
        house_facing_bearing = None
        rear_bearing = None
    
    return {
        'parcel_idx': parcel_idx,
        'parcel_area': parcel.geometry.area,
        'frontage_bearing': parcel_bearing,
        'frontage_direction': bearing_to_direction(parcel_bearing),
        'frontage_length': frontage_length,
        'house_faces_bearing': house_facing_bearing,
        'house_faces_direction': bearing_to_direction(house_facing_bearing),
        'rear_bearing': rear_bearing,
        'rear_direction': bearing_to_direction(rear_bearing),
        'road_bearing': road_bearing,
        'road_direction': bearing_to_direction(road_bearing),
        'road_distance': road_distance,
        'centroid': parcel_centroid
    }

def match_properties_to_parcels(cadastre, gnaf, transactions):
    """
    Match properties from transactions/GNAF to cadastral parcels.
    Returns enhanced dataset with property details.
    """
    print("Matching properties to parcels...")
    
    # Merge transactions with GNAF to get coordinates
    props = transactions.merge(
        gnaf[['gnaf_pid', 'latitude', 'longitude']], 
        left_on='gnaf_pid', 
        right_on='gnaf_pid', 
        how='inner'
    )
    
    print(f"  Found {len(props)} transactions with coordinates")
    
    # Convert to GeoDataFrame
    props_gdf = gpd.GeoDataFrame(
        props,
        geometry=gpd.points_from_xy(props.longitude, props.latitude),
        crs='EPSG:4326'
    )
    
    # Convert to same CRS as cadastre
    props_gdf = props_gdf.to_crs(cadastre.crs)
    
    # Spatial join to find which parcel each property is in
    matched = gpd.sjoin(props_gdf, cadastre, how='left', predicate='within')
    
    # Keep properties that matched to parcels
    matched = matched[matched.index_right.notna()].copy()
    
    print(f"  Matched {len(matched)} properties to parcels")
    
    return matched

def create_orientation_map(cadastre, roads, sample_parcels, output_file='orientation_map.png'):
    """Create a visualization showing parcel orientations"""
    
    fig, ax = plt.subplots(figsize=(16, 14))
    
    # Plot all cadastral parcels
    cadastre.plot(ax=ax, facecolor='lightgray', edgecolor='gray', 
                  alpha=0.3, linewidth=0.5, label='All Parcels')
    
    # Plot roads
    roads.plot(ax=ax, color='darkgray', linewidth=1, alpha=0.6, label='Roads')
    
    # Plot sample parcels with orientation arrows
    for idx, parcel_info in sample_parcels.items():
        parcel = cadastre.iloc[idx]
        centroid = parcel_info['centroid']
        
        # Color code by direction
        color_map = {
            'N': 'blue', 'NE': 'cyan', 'E': 'green', 'SE': 'lime',
            'S': 'yellow', 'SW': 'orange', 'W': 'red', 'NW': 'purple'
        }
        
        face_direction = parcel_info['house_faces_direction']
        color = color_map.get(face_direction, 'gray')
        
        # Highlight parcel
        gpd.GeoSeries([parcel.geometry], crs=cadastre.crs).plot(
            ax=ax, facecolor=color, edgecolor='black', 
            alpha=0.6, linewidth=2
        )
        
        # Draw orientation arrow
        if parcel_info['house_faces_bearing'] is not None:
            arrow_length = 30  # meters
            bearing_rad = np.radians(parcel_info['house_faces_bearing'])
            
            dx = arrow_length * np.sin(bearing_rad)
            dy = arrow_length * np.cos(bearing_rad)
            
            ax.arrow(centroid.x, centroid.y, dx, dy,
                    head_width=10, head_length=10,
                    fc=color, ec='black', linewidth=2, zorder=5)
    
    # Add legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='blue', label='North-facing'),
        Patch(facecolor='cyan', label='Northeast-facing'),
        Patch(facecolor='green', label='East-facing'),
        Patch(facecolor='lime', label='Southeast-facing'),
        Patch(facecolor='yellow', label='South-facing'),
        Patch(facecolor='orange', label='Southwest-facing'),
        Patch(facecolor='red', label='West-facing'),
        Patch(facecolor='purple', label='Northwest-facing')
    ]
    ax.legend(handles=legend_elements, loc='upper left', fontsize=10)
    
    ax.set_title('Property Orientation Analysis\n(Arrow shows likely house/living area facing direction)', 
                 fontsize=14, fontweight='bold', pad=20)
    ax.set_xlabel('Easting (m)', fontsize=11)
    ax.set_ylabel('Northing (m)', fontsize=11)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=200, bbox_inches='tight')
    print(f"\n✓ Saved map: {output_file}")
    plt.close()

def create_summary_statistics(results_df):
    """Generate summary statistics and visualizations"""
    
    # Distribution of orientations
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    # 1. House facing direction distribution
    ax1 = axes[0, 0]
    direction_counts = results_df['house_faces_direction'].value_counts()
    direction_counts.plot(kind='bar', ax=ax1, color='steelblue')
    ax1.set_title('Distribution of House Facing Directions', fontsize=12, fontweight='bold')
    ax1.set_xlabel('Direction')
    ax1.set_ylabel('Count')
    ax1.grid(True, alpha=0.3)
    
    # 2. Bearing distribution (circular histogram)
    ax2 = axes[0, 1]
    bearings = results_df['house_faces_bearing'].dropna()
    ax2.hist(bearings, bins=36, color='coral', edgecolor='black', alpha=0.7)
    ax2.set_title('Distribution of House Facing Bearings', fontsize=12, fontweight='bold')
    ax2.set_xlabel('Bearing (degrees)')
    ax2.set_ylabel('Count')
    ax2.grid(True, alpha=0.3)
    ax2.set_xlim(0, 360)
    
    # 3. Parcel area distribution
    ax3 = axes[1, 0]
    areas = results_df['parcel_area'].dropna()
    ax3.hist(areas, bins=50, color='green', edgecolor='black', alpha=0.7)
    ax3.set_title('Distribution of Parcel Areas', fontsize=12, fontweight='bold')
    ax3.set_xlabel('Area (m²)')
    ax3.set_ylabel('Count')
    ax3.grid(True, alpha=0.3)
    
    # 4. Distance to nearest road
    ax4 = axes[1, 1]
    distances = results_df['road_distance'].dropna()
    ax4.hist(distances, bins=50, color='purple', edgecolor='black', alpha=0.7)
    ax4.set_title('Distribution of Distance to Nearest Road', fontsize=12, fontweight='bold')
    ax4.set_xlabel('Distance (m)')
    ax4.set_ylabel('Count')
    ax4.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('orientation_statistics.png', dpi=200, bbox_inches='tight')
    print("✓ Saved statistics: orientation_statistics.png")
    plt.close()

def main():
    """Main analysis pipeline"""
    
    print("\n" + "="*80)
    print("PROPERTY ORIENTATION ANALYSIS")
    print("Sydney Lower North Shore Area")
    print("="*80 + "\n")
    
    # Load data
    cadastre, roads, gnaf, transactions = load_data()
    
    # Analyze all parcels
    print("Analyzing parcel orientations...")
    print("="*80)
    
    all_results = []
    
    for idx, parcel in cadastre.iterrows():
        result = analyze_property_orientation(parcel, roads, idx)
        all_results.append(result)
        
        if (idx + 1) % 100 == 0:
            print(f"  Processed {idx + 1}/{len(cadastre)} parcels...")
    
    print(f"✓ Analyzed {len(all_results)} parcels\n")
    
    # Convert to DataFrame
    results_df = pd.DataFrame(all_results)
    
    # Save detailed results
    results_df.to_csv('parcel_orientations.csv', index=False)
    print("✓ Saved detailed results: parcel_orientations.csv\n")
    
    # Summary statistics
    print("="*80)
    print("SUMMARY STATISTICS")
    print("="*80 + "\n")
    
    print("Orientation Distribution:")
    print(results_df['house_faces_direction'].value_counts())
    print(f"\nMean parcel area: {results_df['parcel_area'].mean():.1f} m²")
    print(f"Median parcel area: {results_df['parcel_area'].median():.1f} m²")
    print(f"\nMean distance to road: {results_df['road_distance'].mean():.1f} m")
    print(f"Median distance to road: {results_df['road_distance'].median():.1f} m")
    
    # Create visualizations
    print("\n" + "="*80)
    print("CREATING VISUALIZATIONS")
    print("="*80 + "\n")
    
    # Sample parcels for detailed map (randomly select 50)
    sample_indices = np.random.choice(len(cadastre), size=min(50, len(cadastre)), replace=False)
    sample_parcels = {idx: all_results[idx] for idx in sample_indices}
    
    create_orientation_map(cadastre, roads, sample_parcels)
    create_summary_statistics(results_df)
    
    # Match with actual properties if available
    print("\n" + "="*80)
    print("MATCHING WITH TRANSACTION DATA")
    print("="*80 + "\n")
    
    matched_props = match_properties_to_parcels(cadastre, gnaf, transactions)
    
    if len(matched_props) > 0:
        # Add orientation info to matched properties
        matched_with_orientation = matched_props.merge(
            results_df, 
            left_on='index_right', 
            right_on='parcel_idx',
            how='left'
        )
        
        # Save matched properties with orientations
        output_cols = ['street', 'suburb', 'bedrooms', 'bathrooms', 'land_size', 
                      'price', 'property_type', 'house_faces_direction', 
                      'house_faces_bearing', 'parcel_area', 'frontage_length']
        
        matched_output = matched_with_orientation[output_cols].copy()
        matched_output.to_csv('properties_with_orientation.csv', index=False)
        print(f"✓ Saved {len(matched_output)} properties with orientation data")
        
        print("\nSample properties:")
        print(matched_output.head(10).to_string(index=False))
    
    print("\n" + "="*80)
    print("ANALYSIS COMPLETE")
    print("="*80)
    print("\nGenerated files:")
    print("  1. parcel_orientations.csv - All parcels with orientation data")
    print("  2. properties_with_orientation.csv - Transaction properties with orientation")
    print("  3. orientation_map.png - Visual map of orientations")
    print("  4. orientation_statistics.png - Statistical distributions")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()