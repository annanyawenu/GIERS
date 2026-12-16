
import math

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from streamlit_folium import st_folium

from utils.data_loader import (
    load_patch_data,
    load_csv,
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
    COLOURS,
    UNKNOWN_LABEL
)

from utils.ui_components import giers_widget_key

from utils.visualizations import (
    apply_chart_theme,
    rank_spatial_units
)

from utils.environmental_engine import (
    EXPOSURE_INDICATORS,
    EXPOSURE_COLOURS,
    prepare_river_associations,
    calculate_environmental_exposure,
    summarize_environmental_exposure,
    summarize_river_exposure,
    summarize_district_exposure,
    summarize_environmental_overlap,
    exposure_status_labels
)

from utils.spatial_maps import build_environmental_exposure_map


configure_page('Environmental Exposure')

sidebar_branding()

page_header(
    'Environmental Exposure',
    'Interactive assessment of river associations, settlement proximity '
    'and surface water presence'
)


try:

    national_patches = load_patch_data()

    river_exposure = load_csv('River Exposure')

    national_boundary = load_spatial('National Boundary')

    river_associations = prepare_river_associations(
        river_exposure,
        national_patches
    )

except Exception as application_error:

    st.error(f'Unable to load environmental data: {application_error}')

    st.stop()


filtered_patches, selected_filters = filter_patch_data(
    national_patches,
    page_key='environmental_exposure'
)


if filtered_patches.empty:

    st.warning('No patches match the selected analytical filters.')

    render_footer()

    st.stop()


available_rivers = sorted(
    river_associations['River'].unique().tolist()
)


st.subheader('Environmental Scenario Controls')

st.caption(
    'These controls modify exploratory exposure conditions, '
    'not the validated baseline risk scores.'
)


scenario_columns = st.columns(2)


with scenario_columns[0]:

    selected_rivers = st.multiselect(
        'River systems',
        options=available_rivers,
        default=available_rivers,
        key=giers_widget_key('environmental_selected_rivers')
    )

    settlement_threshold_km = st.number_input(
        'Maximum settlement distance (km)',
        min_value=0.0,
        value=1.0,
        step=0.1,
        format='%.2f',
        key=giers_widget_key('environmental_settlement_threshold')
    )


with scenario_columns[1]:

    water_threshold_pct = st.slider(
        'Open-water share greater than (%)',
        min_value=0,
        max_value=100,
        value=0,
        key=giers_widget_key('environmental_water_threshold')
    )

    combination_rule = st.radio(
        'Combined environmental conditions',
        options=[
            'At least one condition',
            'All conditions'
        ],
        key=giers_widget_key('environmental_combination_rule')
    )


def reset_environmental_scenario():

    st.session_state[giers_widget_key('environmental_selected_rivers')] = available_rivers
    st.session_state[giers_widget_key('environmental_settlement_threshold')] = 1.0
    st.session_state[giers_widget_key('environmental_water_threshold')] = 0
    st.session_state[giers_widget_key('environmental_combination_rule')] = (
        'At least one condition'
    )


st.button(
    'Reset environmental scenario',
    on_click=reset_environmental_scenario
)


if not selected_rivers:

    st.info(
        'No rivers selected. The river association condition '
        'will not be met for patches with known river information.'
    )


exposure_patches = calculate_environmental_exposure(
    filtered_patches,
    river_associations,
    selected_rivers,
    settlement_threshold_km,
    water_threshold_pct,
    combination_rule
)


environmental_summary = summarize_environmental_exposure(
    exposure_patches
)

environmental_indicators = environmental_summary.set_index(
    'Indicator'
)


st.divider()

st.subheader('Environmental Exposure Indicators')


render_metric_cards([

    (
        'River-associated Patches',
        f"{environmental_indicators.loc['River_Exposure', 'Positive_Patches']:,}"
    ),

    (
        'Patches within Settlement Threshold',
        f"{environmental_indicators.loc['Settlement_Exposure', 'Positive_Patches']:,}"
    ),

    (
        'Patches above Water Threshold',
        f"{environmental_indicators.loc['Surface_Water_Exposure', 'Positive_Patches']:,}"
    ),

    (
        'Combined Conditions Met',
        f"{environmental_indicators.loc['Combined_Exposure', 'Positive_Patches']:,}"
    )

])


estimated_water_area = exposure_patches[
    'Estimated_Open_Water_ha'
].sum(min_count=1)


water_known_count = exposure_patches[
    'open_water_share'
].notna().sum()


settlement_known_count = exposure_patches[
    'near_km'
].notna().sum()


render_metric_cards([

    (
        'Estimated Open-Water Area',
        (
            f'{estimated_water_area:,.2f} ha'
            if water_known_count else 'Unavailable'
        )
    ),

    (
        'Settlement Information Coverage',
        f'{settlement_known_count / len(exposure_patches) * 100:.2f}%'
    ),

    (
        'Surface Water Information Coverage',
        f'{water_known_count / len(exposure_patches) * 100:.2f}%'
    )

])


st.caption(
    'Estimated open-water area uses all selected patches with '
    'known water information, independently of the scenario threshold.'
)


coverage_figure = go.Figure()


for status, column in [

    ('Condition met', 'Positive_Patches'),

    ('Condition not met', 'Negative_Patches'),

    ('Unknown', 'Unknown_Patches')

]:

    coverage_figure.add_trace(
        go.Bar(
            name=status,
            x=environmental_summary['Environmental_Condition'],
            y=environmental_summary[column],
            marker_color=EXPOSURE_COLOURS[status]
        )
    )


coverage_figure.update_layout(
    title='Environmental conditions and information availability',
    barmode='stack',
    yaxis_title='Number of patches'
)


st.plotly_chart(
    apply_chart_theme(coverage_figure, height=420),
    width='stretch',
    key='environmental_coverage_chart'
)


with st.expander('Environmental exposure analytical summary'):

    st.dataframe(
        environmental_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        environmental_summary,
        'GIERS_Environmental_Exposure_Summary.csv',
        key='environmental_summary_download'
    )


st.divider()

st.subheader('River System Intelligence')


if selected_rivers:

    river_summary = summarize_river_exposure(
        exposure_patches,
        river_associations,
        selected_rivers
    )

    river_indicators = {
        'Patches': 'Associated patches',
        'Total_Area_ha': 'Associated disturbed area (ha)',
        'Identified_Districts': 'Identified source districts',
        'Mean_ERI': 'Mean environmental risk score'
    }

    river_indicator = st.selectbox(
        'River comparison indicator',
        options=list(river_indicators),
        format_func=lambda indicator: river_indicators[indicator],
        key=giers_widget_key('environmental_river_indicator')
    )

    river_chart_data = (
        river_summary.dropna(subset=[river_indicator])
        .sort_values(river_indicator)
    )

    river_figure = px.bar(
        river_chart_data,
        x=river_indicator,
        y='River',
        orientation='h',
        labels=river_indicators,
        hover_data=['Patches', 'Total_Area_ha'],
        color_discrete_sequence=[COLOURS['teal']]
    )

    st.plotly_chart(
        apply_chart_theme(river_figure),
        width='stretch',
        key='environmental_river_chart'
    )

    st.dataframe(
        river_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        river_summary,
        'GIERS_Selected_River_Summary.csv',
        key='environmental_river_download'
    )

    st.caption(
        'River-level counts and areas may overlap. '
        'The executive river indicator counts unique patches.'
    )


st.divider()

st.subheader('Settlement and Surface Water Distribution')


distribution_columns = st.columns(2)


with distribution_columns[0]:

    known_settlement_patches = exposure_patches.dropna(
        subset=['near_km']
    )

    if known_settlement_patches.empty:

        st.info('No settlement distance information available.')

    else:

        settlement_figure = px.histogram(
            known_settlement_patches,
            x='near_km',
            nbins=30,
            labels={'near_km': 'Settlement distance (km)'},
            color_discrete_sequence=[COLOURS['teal']],
            title='Settlement proximity distribution'
        )

        settlement_figure.add_vline(
            x=settlement_threshold_km,
            line_dash='dash',
            line_color=COLOURS['risk_red'],
            annotation_text='Selected threshold'
        )

        st.plotly_chart(
            apply_chart_theme(settlement_figure),
            width='stretch',
            key='environmental_settlement_chart'
        )


with distribution_columns[1]:

    known_water_patches = exposure_patches.dropna(
        subset=['open_water_share']
    ).copy()

    if known_water_patches.empty:

        st.info('No surface water information available.')

    else:

        known_water_patches['Open_Water_Pct'] = (
            known_water_patches['open_water_share'] * 100
        )

        water_figure = px.histogram(
            known_water_patches,
            x='Open_Water_Pct',
            nbins=25,
            labels={'Open_Water_Pct': 'Open-water share (%)'},
            color_discrete_sequence=[COLOURS['teal']],
            title='Surface water distribution'
        )

        water_figure.add_vline(
            x=water_threshold_pct,
            line_dash='dash',
            line_color=COLOURS['risk_red'],
            annotation_text='Selected threshold'
        )

        st.plotly_chart(
            apply_chart_theme(water_figure),
            width='stretch',
            key='environmental_water_chart'
        )


st.divider()

st.subheader('Interactive Environmental Exposure Map')


map_control_columns = st.columns(3)


with map_control_columns[0]:

    map_indicator = st.selectbox(
        'Environmental map indicator',
        options=list(EXPOSURE_INDICATORS),
        format_func=lambda indicator: EXPOSURE_INDICATORS[indicator],
        key=giers_widget_key('environmental_map_indicator')
    )


with map_control_columns[1]:

    selected_map_statuses = st.multiselect(
        'Environmental information states',
        options=list(EXPOSURE_COLOURS),
        default=list(EXPOSURE_COLOURS),
        key=giers_widget_key('environmental_map_status')
    )


with map_control_columns[2]:

    map_extent = st.radio(
        'Map extent',
        options=['Selected observations', 'Entire Ghana'],
        key=giers_widget_key('environmental_map_extent')
    )


map_status_labels = exposure_status_labels(
    exposure_patches[map_indicator]
)

map_patches = exposure_patches.loc[
    map_status_labels.isin(selected_map_statuses)
]


show_interactive_map = st.checkbox(
    'Display interactive environmental exposure map',
    value=False,
    key=giers_widget_key('show_environmental_exposure_map')
)


if not show_interactive_map:

    st.caption(
        'Enable the interactive map to visualize '
        'the selected spatial observations.'
    )

elif map_patches.empty:

    st.info('No patches match the selected map conditions.')

else:

    environmental_map = build_environmental_exposure_map(
        map_patches,
        national_boundary,
        map_indicator,
        map_extent
    )

    st_folium(
        environmental_map,
        height=600,
        use_container_width=True,
        returned_objects=[],
        key=giers_widget_key('giers_environmental_map')
    )


legend_columns = st.columns(len(EXPOSURE_COLOURS))


for legend_column, (status, colour) in zip(
    legend_columns,
    EXPOSURE_COLOURS.items()
):

    legend_column.markdown(
        f'<span style="color:{colour}">●</span> {status}',
        unsafe_allow_html=True
    )


st.caption(
    f'{len(map_patches):,} patches match the map selections. '
    'Map-specific selections do not alter the other analytical summaries.'
)


st.divider()

st.subheader('Dynamic District Environmental Rankings')


ranking_controls = st.columns(3)


with ranking_controls[0]:

    ranking_condition = st.selectbox(
        'Environmental condition',
        options=list(EXPOSURE_INDICATORS),
        format_func=lambda indicator: EXPOSURE_INDICATORS[indicator],
        key=giers_widget_key('environmental_ranking_condition')
    )


with ranking_controls[1]:

    ranking_indicators = {
        'Positive_Patches': 'Patches meeting condition',
        'Positive_Area_ha': 'Disturbed area meeting condition (ha)',
        'Exposure_Share_Pct': 'Share of assessed patches (%)',
        'Unknown_Patches': 'Patches with unknown information',
        'Information_Coverage_Pct': 'Information coverage (%)'
    }

    ranking_indicator = st.selectbox(
        'Ranking indicator',
        options=list(ranking_indicators),
        format_func=lambda indicator: ranking_indicators[indicator],
        key=giers_widget_key('environmental_ranking_indicator')
    )


with ranking_controls[2]:

    ranking_direction = st.radio(
        'Ranking direction',
        options=['Top', 'Bottom'],
        horizontal=True,
        key=giers_widget_key('environmental_ranking_direction')
    )


district_exposure = summarize_district_exposure(
    exposure_patches,
    ranking_condition
)


ranking_population = district_exposure.loc[
    district_exposure['Spatial_Unit'].ne(UNKNOWN_LABEL)
].dropna(
    subset=[ranking_indicator]
).copy()


if ranking_indicator in [
    'Positive_Patches',
    'Positive_Area_ha',
    'Exposure_Share_Pct'
]:

    ranking_population = ranking_population.loc[
        ranking_population['Known_Patches'].gt(0)
    ]


if ranking_population.empty:

    st.info('No eligible districts are available for this ranking.')

else:

    available_districts = len(ranking_population)

    if available_districts == 1:

        ranking_quantity = 1

    else:

        ranking_quantity = st.number_input(
            'Number of districts',
            min_value=1,
            max_value=available_districts,
            value=min(10, available_districts),
            step=1,
            key=giers_widget_key(f'environmental_ranking_quantity_{available_districts}')
        )

    ranked_districts = rank_spatial_units(
        ranking_population,
        ranking_indicator,
        ranking_direction,
        int(ranking_quantity)
    )

    page_size = st.selectbox(
        'Districts per chart page',
        options=[10, 25, 50],
        index=1,
        key=giers_widget_key('environmental_ranking_page_size')
    )

    total_pages = math.ceil(
        len(ranked_districts) / page_size
    )

    chart_page = (
        st.number_input(
            'Chart page',
            min_value=1,
            max_value=total_pages,
            value=1,
            step=1,
            key=giers_widget_key(f'environmental_chart_page_{total_pages}')
        )
        if total_pages > 1 else 1
    )

    page_start = (int(chart_page) - 1) * page_size

    displayed_districts = ranked_districts.iloc[
        page_start:page_start + page_size
    ]

    district_figure = px.bar(
        displayed_districts,
        x=ranking_indicator,
        y='Spatial_Unit',
        orientation='h',
        hover_data=[
            'Rank',
            'Known_Patches',
            'Positive_Patches',
            'Unknown_Patches',
            'Information_Coverage_Pct'
        ],
        labels={
            **ranking_indicators,
            'Spatial_Unit': 'Source district'
        },
        color_discrete_sequence=[COLOURS['teal']],
        title=(
            f'{ranking_direction} {len(ranked_districts)} districts '
            f'by {ranking_indicators[ranking_indicator].lower()}'
        )
    )

    district_figure.update_yaxes(
        categoryorder='array',
        categoryarray=displayed_districts[
            'Spatial_Unit'
        ].iloc[::-1].tolist()
    )

    st.plotly_chart(
        apply_chart_theme(
            district_figure,
            height=max(350, len(displayed_districts) * 30 + 100)
        ),
        width='stretch',
        key='environmental_district_ranking_chart'
    )

    st.caption(
        f'{available_districts} eligible districts | '
        f'Showing ranks {page_start + 1} to '
        f'{page_start + len(displayed_districts)} '
        f'of {len(ranked_districts)} selected districts.'
    )

    with st.expander('Complete selected district ranking'):

        st.dataframe(
            ranked_districts.round(2),
            hide_index=True,
            width='stretch'
        )

        download_dataset(
            ranked_districts,
            'GIERS_Environmental_District_Ranking.csv',
            key='environmental_ranking_download'
        )


with st.expander('Complete district environmental profile'):

    st.dataframe(
        district_exposure.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        district_exposure,
        'GIERS_District_Environmental_Profile.csv',
        key='environmental_district_profile_download'
    )


st.divider()

st.subheader('Overlapping Environmental Conditions')


environmental_overlap = summarize_environmental_overlap(
    exposure_patches
)


overlap_chart_data = environmental_overlap.copy()

overlap_chart_data['Combination'] = (
    'River: ' + overlap_chart_data['River_Exposure']
    + ' | Settlement: ' + overlap_chart_data['Settlement_Exposure']
    + ' | Water: ' + overlap_chart_data['Surface_Water_Exposure']
)


overlap_indicator = st.radio(
    'Overlap comparison indicator',
    options=['Patches', 'Total_Area_ha'],
    format_func=lambda indicator: {
        'Patches': 'Number of patches',
        'Total_Area_ha': 'Disturbed area (ha)'
    }[indicator],
    horizontal=True,
    key=giers_widget_key('environmental_overlap_indicator')
)


overlap_figure = px.bar(
    overlap_chart_data.sort_values(overlap_indicator),
    x=overlap_indicator,
    y='Combination',
    orientation='h',
    labels={
        'Patches': 'Number of patches',
        'Total_Area_ha': 'Disturbed area (ha)',
        'Combination': 'Environmental condition combination'
    },
    color_discrete_sequence=[COLOURS['teal']]
)


st.plotly_chart(
    apply_chart_theme(
        overlap_figure,
        height=max(400, len(overlap_chart_data) * 35 + 100)
    ),
    width='stretch',
    key='environmental_overlap_chart'
)


with st.expander('Environmental overlap analytical summary'):

    st.dataframe(
        environmental_overlap.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        environmental_overlap,
        'GIERS_Environmental_Overlap.csv',
        key='environmental_overlap_download'
    )


st.divider()

st.subheader('Export Environmental Scenario')


scenario_export = exposure_patches[
    [
        'id',
        'district',
        'ha',
        'near_km',
        'open_water_share',
        'River_Exposure',
        'Settlement_Exposure',
        'Surface_Water_Exposure',
        'Combined_Exposure',
        'Estimated_Open_Water_ha',
        'Scenario_Settlement_Threshold_km',
        'Scenario_Water_Threshold_Pct',
        'Scenario_Selected_Rivers',
        'Scenario_Combination_Rule'
    ]
]


download_dataset(
    scenario_export,
    'GIERS_Environmental_Scenario.csv',
    key='environmental_scenario_download'
)


render_methodology_note(

    'River associations do not establish water contamination. '
    'Settlement proximity does not establish human exposure or '
    'adverse health outcomes. Open-water presence does not '
    'establish contamination or confirmed mining activity. '

    'Exposure shares use observations with known information '
    'as their denominator. Information coverage is reported '
    'separately. Unknown information is not classified as '
    'a negative environmental condition. '

    'District rankings use original source district identifiers. '
    'Districts with no assessed observations are excluded from '
    'positive-condition rankings. '

    'Exploratory environmental thresholds do not modify '
    'baseline risk scores, intervention tiers or priority areas.'

)


render_footer()
