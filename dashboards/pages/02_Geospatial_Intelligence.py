
import math

import streamlit as st

from streamlit_folium import st_folium

from utils.data_loader import (
    load_patch_data,
    load_spatial
)

from utils.ui_components import (
    configure_page,
    sidebar_branding,
    page_header,
    render_metric_cards,
    filter_patch_data,
    download_dataset,
    render_methodology_note,
    render_footer,
    RISK_COLOURS
)

from utils.ui_components import giers_widget_key

from utils.spatial_maps import (
    MAP_VIEWS,
    SPATIAL_INDICATORS,
    summarize_spatial_grid,
    summarize_spatial_clusters,
    build_geospatial_map
)

from utils.visualizations import (
    rank_spatial_units,
    spatial_ranking_chart
)


configure_page('Geospatial Intelligence')

sidebar_branding()

page_header(
    'Geospatial Intelligence',
    'Interactive spatial exploration of detected disturbance across Ghana'
)


try:

    national_patches = load_patch_data()

    spatial_grid = load_spatial('Spatial Grid')

    national_boundary = load_spatial('National Boundary')

    regional_boundaries = load_spatial('Regional Boundaries')

    district_boundaries = load_spatial('District Boundaries')

except Exception as application_error:

    st.error(f'Unable to load spatial data: {application_error}')

    st.stop()


filtered_patches, selected_filters = filter_patch_data(
    national_patches,
    page_key='geospatial_intelligence'
)


reference_date = national_patches[
    'data_up_to'
].max().strftime('%d %B %Y')


st.caption(
    f'Monitoring reference date: {reference_date}'
)


if filtered_patches.empty:

    st.warning(
        'No disturbance patches match the selected filters.'
    )

    render_footer()

    st.stop()


cluster_summary = summarize_spatial_clusters(
    filtered_patches
)

grid_summary = summarize_spatial_grid(
    filtered_patches
)

priority_patches = filtered_patches.loc[
    filtered_patches['Priority_Area'].eq(True)
]

priority_grid_summary = summarize_spatial_grid(
    priority_patches
)


st.subheader('Spatial Intelligence Indicators')


render_metric_cards([

    (
        'Selected Patches',
        f'{len(filtered_patches):,}'
    ),

    (
        'Disturbed Area',
        f"{filtered_patches['ha'].sum():,.2f} ha"
    ),

    (
        'Represented Clusters',
        f'{len(cluster_summary):,}'
    ),

    (
        'Occupied Grid Cells',
        f'{len(grid_summary):,}'
    ),

    (
        'Represented Priority Cells',
        f'{len(priority_grid_summary):,}'
    )

])


clustered_patch_count = filtered_patches[
    'Cluster_ID'
].ge(0).sum()


unclustered_patch_count = filtered_patches[
    'Cluster_ID'
].eq(-1).sum()


st.caption(
    f'{clustered_patch_count:,} clustered patches | '
    f'{unclustered_patch_count:,} unclustered patches | '
    f'{len(priority_patches):,} patches in established priority areas'
)


st.divider()

st.subheader('Interactive Geospatial Explorer')


map_control_columns = st.columns([2, 2, 2])


with map_control_columns[0]:

    map_view = st.selectbox(
        'Map layer',
        options=MAP_VIEWS,
        key=giers_widget_key('geo_map_view')
    )


with map_control_columns[1]:

    if map_view in [
        'Spatial density grid',
        'Environmental priority areas'
    ]:

        map_indicator = st.selectbox(
            'Map indicator',
            options=list(SPATIAL_INDICATORS),
            format_func=lambda indicator: (
                SPATIAL_INDICATORS[indicator]
            ),
            key=giers_widget_key('geo_grid_map_indicator')
        )

    elif map_view in [
        'Regional choropleth',
        'District choropleth'
    ]:

        map_indicator = st.selectbox(
            'Map indicator',
            options=['Total_Area_ha', 'Patches'],
            format_func=lambda indicator: (
                SPATIAL_INDICATORS[indicator]
            ),
            key=giers_widget_key('geo_admin_map_indicator')
        )

    else:

        map_indicator = 'Total_Area_ha'

        st.caption(
            'Colour: Environmental risk category'
            if map_view == 'Disturbance locations'
            else 'Colour: Spatial cluster membership'
        )


with map_control_columns[2]:

    map_extent = st.radio(
        'Map extent',
        options=[
            'Selected observations',
            'Entire Ghana'
        ],
        key=giers_widget_key('geo_map_extent')
    )


map_patches = filtered_patches.copy()


if map_view == 'DBSCAN clusters':

    available_clusters = sorted(
        cluster_summary['Cluster_ID'].tolist()
    )

    selected_clusters = st.multiselect(
        'Explore specific clusters',
        options=available_clusters,
        format_func=lambda identifier: (
            f'Cluster {identifier}'
        ),
        key=giers_widget_key('geo_selected_clusters')
    )

    include_unclustered = st.checkbox(
        'Include unclustered patches',
        value=True,
        key=giers_widget_key('geo_include_unclustered')
    )

    if selected_clusters:

        map_patches = map_patches.loc[
            map_patches['Cluster_ID'].isin(selected_clusters)
        ]

    elif not include_unclustered:

        map_patches = map_patches.loc[
            map_patches['Cluster_ID'].ge(0)
        ]

    if selected_clusters and include_unclustered:

        unclustered_patches = filtered_patches.loc[
            filtered_patches['Cluster_ID'].eq(-1)
        ]

        map_patches = (
            filtered_patches.loc[
                filtered_patches['id'].isin(
                    map_patches['id']
                )
                | filtered_patches['id'].isin(
                    unclustered_patches['id']
                )
            ]
        )

    st.caption(
        'Cluster selection affects the map only. '
        'Spatial rankings use the main analytical filters.'
    )


if map_view == 'Environmental priority areas':

    map_patches = priority_patches.copy()


show_interactive_map = st.checkbox(
    'Display interactive geospatial map',
    value=False,
    key=giers_widget_key('show_geospatial_map')
)


if not show_interactive_map:

    st.caption(
        'Enable the interactive map to visualize '
        'the selected spatial observations.'
    )

elif map_patches.empty:

    st.info(
        'No observations are available for the selected map layer.'
    )

else:

    spatial_map = build_geospatial_map(
        patch_data=map_patches,
        spatial_grid=spatial_grid,
        national_boundary=national_boundary,
        regional_boundaries=regional_boundaries,
        district_boundaries=district_boundaries,
        map_view=map_view,
        map_indicator=map_indicator,
        map_extent=map_extent
    )

    st_folium(
        spatial_map,
        height=620,
        use_container_width=True,
        returned_objects=[],
        key=giers_widget_key('giers_geospatial_map')
    )


if map_view == 'Disturbance locations':

    legend_columns = st.columns(len(RISK_COLOURS))

    for legend_column, (risk_category, colour) in zip(
        legend_columns,
        RISK_COLOURS.items()
    ):


        legend_column.markdown(
            f'<span style="color:{colour}">●</span> '
            f'{risk_category}',
            unsafe_allow_html=True
        )


elif map_view == 'DBSCAN clusters':

    st.caption(
        'Cluster colours distinguish cluster identifiers. '
        'Grey points represent unclustered observations. '
        'Colours do not indicate environmental risk severity.'
    )


elif map_view in [
    'Regional choropleth',
    'District choropleth'
]:

    membership_column = (
        'Region_ID'
        if map_view == 'Regional choropleth'
        else 'District_Boundary_ID'
    )

    unmatched_patches = map_patches.loc[
        map_patches[membership_column].isna()
    ]

    st.caption(
        f'{len(unmatched_patches):,} selected patches '
        f'({unmatched_patches["ha"].sum():,.2f} ha) '
        'cannot be represented in the selected administrative '
        'choropleth because their boundary assignments are missing.'
    )

    st.caption(
        'Grey administrative units have no selected observations. '
        'This does not establish the absence of disturbance.'
    )


elif map_view == 'Spatial density grid':

    st.caption(
        'Density is calculated using the full 25 km² grid-cell '
        'area and the currently selected observations.'
    )


else:

    st.caption(
        'Priority cells retain the baseline environmental '
        'priority designation established during spatial analytics.'
    )


st.divider()

st.subheader('Dynamic Spatial Rankings')


ranking_scope = st.selectbox(
    'Spatial units to rank',
    options=[
        'DBSCAN clusters',
        'Spatial grid cells',
        'Environmental priority cells'
    ],
    key=giers_widget_key('geo_ranking_scope')
)


ranking_datasets = {
    'DBSCAN clusters': cluster_summary,
    'Spatial grid cells': grid_summary,
    'Environmental priority cells': priority_grid_summary
}


ranking_data = ranking_datasets[ranking_scope].copy()


if ranking_data.empty:

    st.info(
        'No spatial units are available for the selected ranking.'
    )

else:

    ranking_indicators = {
        'Total_Area_ha': 'Total disturbed area (ha)',
        'Patches': 'Number of patches',
        'Mean_ERI': 'Mean environmental risk score',
        'Robust_Priority_Patches': 'Robust priority patches'
    }

    if ranking_scope != 'DBSCAN clusters':

        ranking_indicators.update({
            'Patch_Density_per_km2': 'Patches per km²',
            'Area_Density_ha_per_km2': 'Disturbed hectares per km²'
        })

    ranking_controls = st.columns([2, 1, 1])

    with ranking_controls[0]:

        ranking_indicator = st.selectbox(
            'Ranking indicator',
            options=list(ranking_indicators),
            format_func=lambda indicator: (
                ranking_indicators[indicator]
            ),
            key=giers_widget_key(f'geo_rank_indicator_{ranking_scope}')
        )

    with ranking_controls[1]:

        ranking_direction = st.radio(
            'Ranking direction',
            options=['Top', 'Bottom'],
            horizontal=True,
            key=giers_widget_key('geo_ranking_direction')
        )

    with ranking_controls[2]:

        available_units = len(ranking_data)

        if available_units == 1:

            ranking_quantity = 1

            st.caption('1 spatial unit available')

        else:

            ranking_quantity = st.number_input(
                'Number of spatial units',
                min_value=1,
                max_value=available_units,
                value=min(15, available_units),
                step=1,
                key=(
                    giers_widget_key(f'geo_rank_quantity_{ranking_scope}_{available_units}')
                )
            )

    ranked_spatial_units = rank_spatial_units(
        ranking_data,
        ranking_indicator,
        ranking_direction,
        int(ranking_quantity)
    )

    chart_page_size = st.selectbox(
        'Spatial units per chart page',
        options=[15, 25, 50, 100],
        index=1,
        key=giers_widget_key('geo_chart_page_size')
    )

    total_chart_pages = math.ceil(
        len(ranked_spatial_units) / chart_page_size
    )

    if total_chart_pages > 1:

        chart_page = st.number_input(
            'Chart page',
            min_value=1,
            max_value=total_chart_pages,
            value=1,
            step=1,
            key=giers_widget_key(f'geo_chart_page_{total_chart_pages}')
        )

    else:

        chart_page = 1

    page_start = (
        int(chart_page) - 1
    ) * chart_page_size

    page_end = page_start + chart_page_size

    displayed_spatial_units = ranked_spatial_units.iloc[
        page_start:page_end
    ]

    st.plotly_chart(
        spatial_ranking_chart(
            displayed_spatial_units,
            ranking_indicator,
            ranking_indicators[ranking_indicator],
            (
                f'{ranking_direction} '
                f'{len(ranked_spatial_units)} '
                f'{ranking_scope.lower()}'
            )
        ),
        width='stretch',
        key='geo_spatial_ranking_chart'
    )

    st.caption(
        f'Showing ranks {page_start + 1}–'
        f'{min(page_end, len(ranked_spatial_units))} '
        f'of {len(ranked_spatial_units):,} selected units. '
        f'{available_units:,} units available.'
    )

    with st.expander('Complete selected spatial ranking'):

        st.dataframe(
            ranked_spatial_units.round(2),
            hide_index=True,
            width='stretch'
        )

        download_dataset(
            ranked_spatial_units,
            'GIERS_Selected_Spatial_Ranking.csv',
            key='geo_ranking_download'
        )


st.divider()

st.subheader('Spatial Analytical Data')


with st.expander('DBSCAN cluster summary'):

    st.dataframe(
        cluster_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        cluster_summary,
        'GIERS_Filtered_Cluster_Summary.csv',
        key='geo_cluster_download'
    )


with st.expander('Spatial grid summary'):

    st.dataframe(
        grid_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        grid_summary,
        'GIERS_Filtered_Grid_Summary.csv',
        key='geo_grid_download'
    )


with st.expander('Environmental priority areas'):

    st.dataframe(
        priority_grid_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        priority_grid_summary,
        'GIERS_Filtered_Priority_Areas.csv',
        key='geo_priority_download'
    )


render_methodology_note(

    'Disturbance locations represent patch reference points, '
    'not actual disturbance polygon boundaries. '

    'The 5 km grid assigns the reported area of each patch '
    'to the grid cell containing its reference point. '

    'DBSCAN clusters retain the baseline clustering parameters '
    'of 1,500 metres and five minimum samples. '

    'Environmental priority areas retain their original '
    'spatial designation. Filtering does not rerun clustering '
    'or redefine priority areas. '

    'District choropleths use spatially assigned boundary '
    'identifiers, while source district filters retain the '
    'original administrative identifiers. '

    'Bottom rankings indicate the lowest observed values '
    'among represented spatial units, not necessarily '
    'the safest locations.'

)


render_footer()
