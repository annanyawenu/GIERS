
import colorsys

import numpy as np
import pandas as pd
import geopandas as gpd
import folium

from branca.colormap import LinearColormap

from utils.ui_components import COLOURS, RISK_COLOURS


MAP_VIEWS = [
    'Disturbance locations',
    'Regional choropleth',
    'District choropleth',
    'Spatial density grid',
    'DBSCAN clusters',
    'Environmental priority areas'
]


SPATIAL_INDICATORS = {
    'Total_Area_ha': 'Total disturbed area (ha)',
    'Patches': 'Number of patches',
    'Patch_Density_per_km2': 'Patches per km²',
    'Area_Density_ha_per_km2': 'Disturbed hectares per km²'
}


GRID_AREA_KM2 = 25


def summarize_spatial_units(patch_data, grouping_columns):

    return (
        patch_data.groupby(grouping_columns, dropna=False)
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum'),
            Mean_ERI=('ERI_Score', 'mean'),
            Robust_Priority_Patches=(
                'Monitoring_Priority',
                lambda values: values.eq('Robust Priority').sum()
            )
        )
        .reset_index()
    )


def summarize_spatial_grid(patch_data):

    grid_summary = summarize_spatial_units(
        patch_data,
        ['Grid_X', 'Grid_Y']
    )

    grid_summary['Patch_Density_per_km2'] = (
        grid_summary['Patches'] / GRID_AREA_KM2
    )

    grid_summary['Area_Density_ha_per_km2'] = (
        grid_summary['Total_Area_ha'] / GRID_AREA_KM2
    )

    grid_summary['Spatial_Unit'] = (
        grid_summary['Grid_X'].astype(str)
        + ' / '
        + grid_summary['Grid_Y'].astype(str)
    )

    return grid_summary


def summarize_spatial_clusters(patch_data):

    clustered_patches = patch_data.loc[
        patch_data['Cluster_ID'].ge(0)
    ]

    cluster_summary = summarize_spatial_units(
        clustered_patches,
        ['Cluster_ID']
    )

    cluster_summary['Spatial_Unit'] = (
        'Cluster '
        + cluster_summary['Cluster_ID'].astype(str)
    )

    return cluster_summary


def cluster_colour(cluster_identifier):

    if cluster_identifier < 0:
        return COLOURS['unknown']

    hue = (int(cluster_identifier) * 0.61803398875) % 1

    red, green, blue = colorsys.hsv_to_rgb(
        hue, 0.72, 0.80
    )

    return '#{:02x}{:02x}{:02x}'.format(
        int(red * 255),
        int(green * 255),
        int(blue * 255)
    )


def create_base_map(
    national_boundary,
    patch_data,
    map_extent
):

    spatial_map = folium.Map(
        location=[7.95, -1.02],
        zoom_start=7,
        tiles='OpenStreetMap',
        control_scale=True,
        prefer_canvas=True
    )

    folium.GeoJson(
        national_boundary,
        name='National boundary',
        style_function=lambda feature: {
            'color': COLOURS['forest'],
            'weight': 2,
            'fillOpacity': 0
        }
    ).add_to(spatial_map)

    if map_extent == 'Selected observations' and not patch_data.empty:

        spatial_map.fit_bounds(
            [
                [
                    patch_data['lat'].min(),
                    patch_data['lon'].min()
                ],
                [
                    patch_data['lat'].max(),
                    patch_data['lon'].max()
                ]
            ],
            max_zoom=11
        )

    else:

        west, south, east, north = national_boundary.total_bounds

        spatial_map.fit_bounds([
            [south, west],
            [north, east]
        ])

    return spatial_map


def add_disturbance_points(
    spatial_map,
    patch_data,
    colour_by='Risk category'
):

    point_data = patch_data[
        [
            'id',
            'district',
            'ha',
            'lat',
            'lon',
            'Risk_Category',
            'ERI_Score',
            'Cluster_ID'
        ]
    ].copy()

    point_data['district'] = (
        point_data['district'].fillna('Unknown')
    )

    point_data['Cluster_Label'] = np.where(
        point_data['Cluster_ID'].ge(0),
        'Cluster ' + point_data['Cluster_ID'].astype(str),
        'Unclustered'
    )

    if colour_by == 'Cluster membership':

        point_data['Map_Colour'] = (
            point_data['Cluster_ID'].map(cluster_colour)
        )

    else:

        point_data['Map_Colour'] = (
            point_data['Risk_Category']
            .map(RISK_COLOURS)
            .fillna(COLOURS['unknown'])
        )

    point_data['ha'] = point_data['ha'].round(2)

    point_data['ERI_Score'] = (
        point_data['ERI_Score'].round(2)
    )

    disturbance_points = gpd.GeoDataFrame(
        point_data,
        geometry=gpd.points_from_xy(
            point_data['lon'],
            point_data['lat']
        ),
        crs='EPSG:4326'
    )

    folium.GeoJson(
        disturbance_points.to_json(drop_id=True),
        name=colour_by,
        marker=folium.CircleMarker(
            radius=4,
            weight=0,
            fill=True,
            fill_opacity=0.75
        ),
        style_function=lambda feature: {
            'color': feature['properties']['Map_Colour'],
            'fillColor': feature['properties']['Map_Colour']
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                'id',
                'district',
                'ha',
                'Risk_Category',
                'ERI_Score',
                'Cluster_Label'
            ],
            aliases=[
                'Patch identifier:',
                'Source district:',
                'Disturbed area (ha):',
                'Risk category:',
                'Environmental risk score:',
                'Spatial cluster:'
            ]
        )
    ).add_to(spatial_map)

    return spatial_map


def prepare_grid_map(spatial_grid, patch_data):

    grid_summary = summarize_spatial_grid(patch_data)

    grid_geometry = spatial_grid[
        ['Grid_X', 'Grid_Y', 'geometry']
    ].copy()

    for coordinate in ['Grid_X', 'Grid_Y']:

        grid_geometry[coordinate] = pd.to_numeric(
            grid_geometry[coordinate],
            errors='raise'
        )

        grid_summary[coordinate] = pd.to_numeric(
            grid_summary[coordinate],
            errors='raise'
        )

    grid_map_data = grid_geometry.merge(
        grid_summary,
        on=['Grid_X', 'Grid_Y'],
        how='inner',
        validate='one_to_one'
    )

    if len(grid_map_data) != len(grid_summary):

        raise ValueError(
            'Selected spatial grid identifiers could not be reconciled'
        )

    return grid_map_data


def prepare_administrative_map(
    administrative_boundaries,
    patch_data,
    membership_column
):

    matched_patches = patch_data.loc[
        patch_data[membership_column].notna()
    ]

    administrative_summary = summarize_spatial_units(
        matched_patches,
        [membership_column]
    )

    administrative_summary[membership_column] = (
        administrative_summary[membership_column].astype('string')
    )

    boundary_geometry = administrative_boundaries[
        ['shapeID', 'shapeName', 'geometry']
    ].copy()

    boundary_geometry['shapeID'] = (
        boundary_geometry['shapeID'].astype('string')
    )

    if not set(
        administrative_summary[membership_column]
    ).issubset(set(boundary_geometry['shapeID'])):

        raise ValueError(
            'Administrative identifiers could not be reconciled'
        )

    administrative_map_data = boundary_geometry.merge(
        administrative_summary,
        left_on='shapeID',
        right_on=membership_column,
        how='left',
        validate='one_to_one'
    )

    administrative_map_data['Spatial_Unit'] = (
        administrative_map_data['shapeName']
    )

    return administrative_map_data


def add_polygon_layer(
    spatial_map,
    polygon_data,
    indicator,
    layer_name
):

    polygon_data = polygon_data.copy()

    if polygon_data.empty:
        return spatial_map

    known_values = polygon_data[indicator].dropna()

    colour_scale = None

    if not known_values.empty:

        minimum_value = float(known_values.min())
        maximum_value = float(known_values.max())

        if maximum_value > minimum_value:

            colour_scale = LinearColormap(
                colors=[
                    '#DDEDE5',
                    '#75B29A',
                    '#287271',
                    '#103D36'
                ],
                vmin=minimum_value,
                vmax=maximum_value,
                caption=SPATIAL_INDICATORS[indicator]
            )

    def assign_polygon_colour(value):

        if pd.isna(value):
            return '#D5D9D8'

        if colour_scale is None:
            return COLOURS['teal']

        return colour_scale(float(value))

    polygon_data['Map_Colour'] = (
        polygon_data[indicator].map(assign_polygon_colour)
    )

    polygon_data['Displayed_Value'] = polygon_data[indicator].map(
        lambda value: (
            'No selected observations'
            if pd.isna(value)
            else f'{value:,.2f}'
        )
    )

    polygon_data['Displayed_Patches'] = polygon_data['Patches'].map(
        lambda value: (
            'No selected observations'
            if pd.isna(value)
            else f'{value:,.0f}'
        )
    )

    polygon_data['Displayed_Area'] = polygon_data['Total_Area_ha'].map(
        lambda value: (
            'No selected observations'
            if pd.isna(value)
            else f'{value:,.2f}'
        )
    )

    display_columns = [
        'Spatial_Unit',
        'Map_Colour',
        'Displayed_Value',
        'Displayed_Patches',
        'Displayed_Area',
        'geometry'
    ]

    folium.GeoJson(
        polygon_data[display_columns].to_json(drop_id=True),
        name=layer_name,
        style_function=lambda feature: {
            'fillColor': feature['properties']['Map_Colour'],
            'color': '#64756F',
            'weight': 0.7,
            'fillOpacity': 0.75
        },
        highlight_function=lambda feature: {
            'weight': 2,
            'color': COLOURS['forest']
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                'Spatial_Unit',
                'Displayed_Value',
                'Displayed_Patches',
                'Displayed_Area'
            ],
            aliases=[
                'Spatial unit:',
                SPATIAL_INDICATORS[indicator] + ':',
                'Detected patches:',
                'Disturbed area (ha):'
            ]
        )
    ).add_to(spatial_map)

    if colour_scale is not None:
        colour_scale.add_to(spatial_map)

    return spatial_map


def build_geospatial_map(
    patch_data,
    spatial_grid,
    national_boundary,
    regional_boundaries,
    district_boundaries,
    map_view,
    map_indicator='Total_Area_ha',
    map_extent='Selected observations'
):

    mapped_patches = patch_data.copy()

    if map_view == 'Environmental priority areas':

        mapped_patches = mapped_patches.loc[
            mapped_patches['Priority_Area'].eq(True)
        ]

    spatial_map = create_base_map(
        national_boundary,
        mapped_patches,
        map_extent
    )

    if map_view == 'Disturbance locations':

        add_disturbance_points(
            spatial_map,
            mapped_patches,
            colour_by='Risk category'
        )

    elif map_view == 'DBSCAN clusters':

        add_disturbance_points(
            spatial_map,
            mapped_patches,
            colour_by='Cluster membership'
        )

    elif map_view in [
        'Spatial density grid',
        'Environmental priority areas'
    ]:

        grid_map_data = prepare_grid_map(
            spatial_grid,
            mapped_patches
        )

        add_polygon_layer(
            spatial_map,
            grid_map_data,
            map_indicator,
            map_view
        )

    elif map_view in [
        'Regional choropleth',
        'District choropleth'
    ]:

        if map_view == 'Regional choropleth':

            selected_boundaries = regional_boundaries
            membership_column = 'Region_ID'

        else:

            selected_boundaries = district_boundaries
            membership_column = 'District_Boundary_ID'

        administrative_map_data = prepare_administrative_map(
            selected_boundaries,
            mapped_patches,
            membership_column
        )

        add_polygon_layer(
            spatial_map,
            administrative_map_data,
            map_indicator,
            map_view
        )

    else:

        raise ValueError(f'Unsupported map view: {map_view}')

    folium.GeoJson(
        regional_boundaries,
        name='Regional boundary outlines',
        show=False,
        style_function=lambda feature: {
            'color': '#34495E',
            'weight': 1,
            'fillOpacity': 0
        }
    ).add_to(spatial_map)

    folium.LayerControl(
        collapsed=False
    ).add_to(spatial_map)

    return spatial_map


def build_environmental_exposure_map(
    exposure_patches,
    national_boundary,
    indicator,
    map_extent='Selected observations'
):

    from utils.environmental_engine import (
        EXPOSURE_INDICATORS,
        EXPOSURE_COLOURS,
        exposure_status_labels
    )

    spatial_map = create_base_map(
        national_boundary,
        exposure_patches,
        map_extent
    )

    if exposure_patches.empty:
        return spatial_map

    map_data = exposure_patches[
        [
            'id',
            'district',
            'ha',
            'lat',
            'lon',
            'near',
            'near_km',
            'open_water_share',
            'associated_rivers',
            indicator
        ]
    ].copy()

    map_data['Exposure_Status'] = exposure_status_labels(
        map_data[indicator]
    )

    map_data['Map_Colour'] = (
        map_data['Exposure_Status'].map(EXPOSURE_COLOURS)
    )

    map_data['Settlement_Distance'] = map_data['near_km'].map(
        lambda value: (
            'Unknown'
            if pd.isna(value)
            else f'{value:,.2f} km'
        )
    )

    map_data['Open_Water_Share'] = map_data['open_water_share'].map(
        lambda value: (
            'Unknown'
            if pd.isna(value)
            else f'{value * 100:.2f}%'
        )
    )

    for column in ['district', 'near', 'associated_rivers']:

        map_data[column] = (
            map_data[column].astype('string').fillna('Not recorded')
        )

    map_data['ha'] = map_data['ha'].round(2)

    map_data = map_data.drop(
        columns=[indicator, 'near_km', 'open_water_share']
    )

    environmental_points = gpd.GeoDataFrame(
        map_data,
        geometry=gpd.points_from_xy(
            map_data['lon'],
            map_data['lat']
        ),
        crs='EPSG:4326'
    )

    folium.GeoJson(
        environmental_points.to_json(drop_id=True),
        name=EXPOSURE_INDICATORS[indicator],
        marker=folium.CircleMarker(
            radius=4,
            weight=0,
            fill=True,
            fill_opacity=0.8
        ),
        style_function=lambda feature: {
            'color': feature['properties']['Map_Colour'],
            'fillColor': feature['properties']['Map_Colour']
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                'id',
                'district',
                'ha',
                'near',
                'Settlement_Distance',
                'Open_Water_Share',
                'associated_rivers',
                'Exposure_Status'
            ],
            aliases=[
                'Patch identifier:',
                'Source district:',
                'Disturbed area (ha):',
                'Nearby settlement:',
                'Settlement distance:',
                'Open-water share:',
                'Associated rivers:',
                'Environmental condition:'
            ]
        )
    ).add_to(spatial_map)

    folium.LayerControl().add_to(spatial_map)

    return spatial_map


def build_regulatory_map(
    regulatory_patches,
    national_boundary,
    category_column,
    category_colours,
    map_extent='Selected observations'
):

    from html import escape

    spatial_map = create_base_map(
        national_boundary,
        regulatory_patches,
        map_extent
    )

    if regulatory_patches.empty:
        return spatial_map

    map_data = regulatory_patches[
        [
            'id',
            'district',
            'ha',
            'lat',
            'lon',
            'licence',
            'Classification_Status',
            'Monitoring_Priority'
        ]
    ].copy()

    map_data['Map_Category'] = (
        regulatory_patches[category_column]
        .astype('string')
        .fillna('Unknown')
    )

    map_data['Map_Colour'] = (
        map_data['Map_Category']
        .map(category_colours)
        .fillna(COLOURS['unknown'])
    )

    for column in [
        'id',
        'district',
        'licence',
        'Classification_Status',
        'Monitoring_Priority',
        'Map_Category'
    ]:

        map_data[column] = (
            map_data[column]
            .astype('string')
            .fillna('Unknown')
            .map(escape)
        )

    map_data['ha'] = map_data['ha'].round(2)

    regulatory_points = gpd.GeoDataFrame(
        map_data,
        geometry=gpd.points_from_xy(
            map_data['lon'],
            map_data['lat']
        ),
        crs='EPSG:4326'
    )

    folium.GeoJson(
        regulatory_points.to_json(drop_id=True),
        name='Regulatory observations',
        marker=folium.CircleMarker(
            radius=4,
            weight=0,
            fill=True,
            fill_opacity=0.8
        ),
        style_function=lambda feature: {
            'color': feature['properties']['Map_Colour'],
            'fillColor': feature['properties']['Map_Colour']
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                'id',
                'district',
                'ha',
                'licence',
                'Classification_Status',
                'Monitoring_Priority',
                'Map_Category'
            ],
            aliases=[
                'Patch identifier:',
                'Source district:',
                'Disturbed area (ha):',
                'Authorization category:',
                'Source classification:',
                'Monitoring priority:',
                'Selected regulatory indicator:'
            ]
        )
    ).add_to(spatial_map)

    folium.LayerControl().add_to(spatial_map)

    return spatial_map


def build_environmental_risk_map(
    scenario_patches,
    national_boundary,
    map_indicator,
    map_extent='Selected observations'
):

    import folium
    import geopandas as gpd

    from html import escape
    from branca.colormap import LinearColormap

    from utils.ui_components import (
        RISK_COLOURS,
        PRIORITY_COLOURS,
        COLOURS
    )

    risk_map = folium.Map(
        location=[7.9, -1.0],
        zoom_start=7,
        tiles='CartoDB positron',
        control_scale=True
    )

    folium.GeoJson(
        national_boundary[['geometry']].to_json(),
        name='Ghana national boundary',
        style_function=lambda feature: {
            'color': COLOURS['forest'],
            'weight': 1.5,
            'fillOpacity': 0
        }
    ).add_to(risk_map)

    if scenario_patches.empty:
        return risk_map

    map_data = scenario_patches[
        [
            'id',
            'district',
            'ha',
            'lat',
            'lon',
            'ERI_Score',
            'Scenario_ERI_Score',
            'Scenario_ERI_Lower_Bound',
            'Scenario_ERI_Upper_Bound',
            'Scenario_Risk_Category',
            'Scenario_Monitoring_Priority'
        ]
    ].copy()

    if map_indicator in [
        'Risk_Category',
        'Scenario_Risk_Category'
    ]:

        map_colours = RISK_COLOURS

    elif map_indicator in [
        'Monitoring_Priority',
        'Scenario_Monitoring_Priority'
    ]:

        map_colours = PRIORITY_COLOURS

    else:

        map_colours = None

    if map_colours is not None:

        map_data['Map_Label'] = (
            scenario_patches[map_indicator]
            .astype('string')
            .fillna('Unknown')
        )

        map_data['Map_Colour'] = (
            map_data['Map_Label']
            .map(map_colours)
            .fillna(COLOURS['unknown'])
        )

    else:

        colour_sequence = (
            ['#F5E9C7', '#D4A44C', '#B94D40']
            if map_indicator == 'Scenario_ERI_Uncertainty_Width'
            else ['#B94D40', '#D4A44C', '#287271']
        )

        risk_colour_scale = LinearColormap(
            colors=colour_sequence,
            vmin=0,
            vmax=100,
            caption=(
                'Uncertainty width (ERI points)'
                if map_indicator == 'Scenario_ERI_Uncertainty_Width'
                else 'Risk information coverage (%)'
            )
        )

        map_data['Map_Label'] = (
            scenario_patches[map_indicator].round(2)
        )

        map_data['Map_Colour'] = (
            scenario_patches[map_indicator]
            .map(risk_colour_scale)
        )

        risk_colour_scale.add_to(risk_map)

    for column in [
        'id',
        'district',
        'Scenario_Risk_Category',
        'Scenario_Monitoring_Priority',
        'Map_Label'
    ]:

        map_data[column] = (
            map_data[column]
            .astype('string')
            .fillna('Unknown')
            .map(escape)
        )

    risk_points = gpd.GeoDataFrame(
        map_data.round(2),
        geometry=gpd.points_from_xy(
            map_data['lon'],
            map_data['lat']
        ),
        crs='EPSG:4326'
    )

    folium.GeoJson(
        risk_points.to_json(drop_id=True),
        name='Environmental risk observations',
        marker=folium.CircleMarker(
            radius=4,
            weight=0,
            fill=True,
            fill_opacity=0.85
        ),
        style_function=lambda feature: {
            'color': feature['properties']['Map_Colour'],
            'fillColor': feature['properties']['Map_Colour']
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                'id',
                'district',
                'ha',
                'ERI_Score',
                'Scenario_ERI_Score',
                'Scenario_ERI_Lower_Bound',
                'Scenario_ERI_Upper_Bound',
                'Scenario_Risk_Category',
                'Scenario_Monitoring_Priority',
                'Map_Label'
            ],
            aliases=[
                'Patch identifier:',
                'Source district:',
                'Disturbed area (ha):',
                'Baseline ERI:',
                'Scenario ERI:',
                'Lower bound:',
                'Upper bound:',
                'Scenario risk category:',
                'Scenario monitoring priority:',
                'Selected map indicator:'
            ]
        )
    ).add_to(risk_map)

    if map_extent == 'Entire Ghana':

        min_lon, min_lat, max_lon, max_lat = (
            national_boundary.total_bounds
        )

    else:

        min_lon, min_lat, max_lon, max_lat = (
            risk_points.total_bounds
        )

    risk_map.fit_bounds(
        [[min_lat, min_lon], [max_lat, max_lon]],
        max_zoom=11
    )

    folium.LayerControl().add_to(risk_map)

    return risk_map


def build_resource_allocation_map(
    allocation_candidates,
    allocated_patches,
    administrative_queue,
    national_boundary,
    selected_statuses,
    map_extent='Selected observations'
):

    import html
    import folium
    import pandas as pd

    from utils.allocation_engine import ALLOCATION_COLOURS

    map_candidates = allocation_candidates.copy()

    map_candidates['Allocation_Status'] = (
        map_candidates['id']
        .isin(allocated_patches['id'])
        .map({
            True: 'Selected for Monitoring',
            False: 'Not Selected'
        })
    )

    administrative_locations = administrative_queue.copy()

    administrative_locations['Allocation_Status'] = (
        'Administrative Verification Required'
    )

    map_candidates = pd.concat(
        [map_candidates, administrative_locations],
        ignore_index=True
    )

    map_candidates = map_candidates.loc[
        map_candidates['Allocation_Status'].isin(selected_statuses)
    ].copy()

    map_candidates = map_candidates.dropna(
        subset=['lat', 'lon']
    )

    allocation_map = create_base_map(
        national_boundary,
        map_candidates,
        (
            map_extent
            if not map_candidates.empty
            else 'National extent'
        )
    )

    for allocation_status in selected_statuses:

        status_locations = map_candidates.loc[
            map_candidates['Allocation_Status'].eq(allocation_status)
        ]

        if status_locations.empty:

            continue

        allocation_features = []

        for _, location in status_locations.iterrows():

            allocation_features.append({
                'type': 'Feature',
                'geometry': {
                    'type': 'Point',
                    'coordinates': [
                        float(location['lon']),
                        float(location['lat'])
                    ]
                },
                'properties': {
                    'Patch_ID': html.escape(str(location['id'])),
                    'District': (
                        html.escape(str(location['district']))
                        if pd.notna(location['district'])
                        else 'Unassigned / Unknown'
                    ),
                    'Disturbed_Area': f"{location['ha']:,.2f} ha",
                    'Priority_Tier': str(location['Priority_Order']),
                    'Risk_Lower_Bound': (
                        f"{location['ERI_Lower_Bound']:.2f}"
                    ),
                    'Allocation_Status': allocation_status
                }
            })

        status_colour = ALLOCATION_COLOURS[allocation_status]

        folium.GeoJson(
            {
                'type': 'FeatureCollection',
                'features': allocation_features
            },
            name=allocation_status,
            marker=folium.CircleMarker(
                radius=4,
                color=status_colour,
                fill=True,
                fill_color=status_colour,
                fill_opacity=0.75,
                weight=1
            ),
            tooltip=folium.GeoJsonTooltip(
                fields=[
                    'Patch_ID',
                    'District',
                    'Disturbed_Area',
                    'Priority_Tier',
                    'Risk_Lower_Bound',
                    'Allocation_Status'
                ],
                aliases=[
                    'Patch ID:',
                    'District:',
                    'Disturbed area:',
                    'Priority tier:',
                    'ERI lower bound:',
                    'Allocation status:'
                ]
            )
        ).add_to(allocation_map)

    folium.LayerControl(
        collapsed=False
    ).add_to(allocation_map)

    return allocation_map
