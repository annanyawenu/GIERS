
import math

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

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
    COLOURS,
    UNKNOWN_LABEL
)

from utils.ui_components import giers_widget_key

from utils.visualizations import (
    apply_chart_theme,
    rank_spatial_units
)

from utils.environmental_engine import (
    exposure_status_labels,
    EXPOSURE_COLOURS
)

from utils.regulatory_engine import (
    REGULATORY_INDICATORS,
    prepare_regulatory_data,
    summarize_regulatory_categories,
    summarize_regulatory_indicators,
    summarize_regulatory_districts,
    summarize_classification_relationship,
    evaluate_classification_agreement
)

from utils.spatial_maps import build_regulatory_map


configure_page('Regulatory Intelligence')

sidebar_branding()

page_header(
    'Regulatory Intelligence',
    'Mining authorization, regulatory screening and '
    'classification intelligence'
)


try:

    national_patches = load_patch_data()

    national_boundary = load_spatial('National Boundary')

except Exception as application_error:

    st.error(f'Unable to load regulatory data: {application_error}')

    st.stop()


filtered_patches, selected_filters = filter_patch_data(
    national_patches,
    page_key='regulatory_intelligence'
)


if filtered_patches.empty:

    st.warning('No patches match the selected analytical filters.')

    render_footer()

    st.stop()


regulatory_patches = prepare_regulatory_data(
    filtered_patches
)


regulatory_summary = summarize_regulatory_indicators(
    regulatory_patches
)

regulatory_statistics = regulatory_summary.set_index(
    'Indicator'
)


screening_statistics = regulatory_statistics.loc[
    'Regulatory_Screening'
]

classification_statistics = regulatory_statistics.loc[
    'Likely_Galamsey'
]


selected_area = regulatory_patches['ha'].sum()

screening_area_share = (
    screening_statistics['Positive_Area_ha']
    / selected_area * 100
)


st.subheader('Regulatory Intelligence Indicators')


render_metric_cards([

    (
        'Screened Patches',
        f"{screening_statistics['Positive_Patches']:,.0f}"
    ),

    (
        'Regulatory Screening Area',
        f"{screening_statistics['Positive_Area_ha']:,.2f} ha"
    ),

    (
        'Screening Area Share',
        f'{screening_area_share:.2f}%'
    )

])


render_metric_cards([

    (
        'Source-classified Likely Galamsey',
        f"{classification_statistics['Positive_Patches']:,.0f}"
    ),

    (
        'Unknown Classifications',
        f"{classification_statistics['Unknown_Patches']:,.0f}"
    ),

    (
        'Classification Coverage',
        f"{classification_statistics['Information_Coverage_Pct']:.2f}%"
    )

])


st.caption(
    'All indicators refer to the selected observations. '
    'Regulatory screening does not establish a legal violation.'
)


st.divider()

st.subheader('Mining Authorization and Classification')


authorization_summary = summarize_regulatory_categories(
    regulatory_patches,
    'licence'
)

classification_summary = summarize_regulatory_categories(
    regulatory_patches,
    'Classification_Status'
)


authorization_colours = {
    'no licence': '#B94D40',
    'prospecting only': '#D4A44C',
    'large-scale lease': '#287271',
    'small-scale licence': '#42958B',
    'restricted lease': '#64748B',
    UNKNOWN_LABEL: '#94A3B8'
}

classification_colours = {
    'Likely Galamsey': '#D4A44C',
    'Not Classified as Likely': '#287271',
    'Unknown': '#94A3B8'
}


comparison_indicators = {
    'Patches': 'Number of patches',
    'Total_Area_ha': 'Disturbed area (ha)',
    'Patch_Share_Pct': 'Share of selected patches (%)',
    'Area_Share_Pct': 'Share of selected area (%)'
}


comparison_indicator = st.selectbox(
    'Distribution comparison indicator',
    options=list(comparison_indicators),
    format_func=lambda indicator: comparison_indicators[indicator],
    key=giers_widget_key('regulatory_comparison_indicator')
)


comparison_columns = st.columns(2)


for chart_column, category_summary, chart_title, colours in [

    (
        comparison_columns[0],
        authorization_summary,
        'Mining authorization distribution',
        authorization_colours
    ),

    (
        comparison_columns[1],
        classification_summary,
        'Source classification distribution',
        classification_colours
    )

]:

    with chart_column:

        category_figure = px.bar(
            category_summary.sort_values(comparison_indicator),
            x=comparison_indicator,
            y='Category',
            orientation='h',
            color='Category',
            color_discrete_map=colours,
            labels=comparison_indicators,
            hover_data=list(comparison_indicators),
            title=chart_title
        )

        category_figure.update_layout(
            showlegend=False,
            yaxis_title=None
        )

        st.plotly_chart(
            apply_chart_theme(category_figure),
            width='stretch',
            key=f'regulatory_distribution_{chart_title}'
        )


with st.expander('Authorization and classification summaries'):

    st.dataframe(
        authorization_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        authorization_summary,
        'GIERS_Authorization_Summary.csv',
        key='regulatory_authorization_download'
    )

    st.dataframe(
        classification_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        classification_summary,
        'GIERS_Classification_Summary.csv',
        key='regulatory_classification_download'
    )


st.divider()

st.subheader('Authorization and Classification Relationship')


classification_relationship = (
    summarize_classification_relationship(regulatory_patches)
)


relationship_indicator = st.radio(
    'Relationship comparison indicator',
    options=['Patches', 'Total_Area_ha'],
    format_func=lambda indicator: comparison_indicators[indicator],
    horizontal=True,
    key=giers_widget_key('regulatory_relationship_indicator')
)


relationship_figure = px.bar(
    classification_relationship,
    x='licence',
    y=relationship_indicator,
    color='Classification_Status',
    color_discrete_map=classification_colours,
    barmode='stack',
    labels={
        'licence': 'Authorization category',
        'Classification_Status': 'Source classification',
        **comparison_indicators
    }
)


st.plotly_chart(
    apply_chart_theme(relationship_figure, height=420),
    width='stretch',
    key='regulatory_relationship_chart'
)


classification_agreement = evaluate_classification_agreement(
    regulatory_patches
)


with st.expander('Classification relationship diagnostic'):

    render_metric_cards([

        (
            'Comparable Observations',
            f"{classification_agreement['Comparable_Patches']:,}"
        ),

        (
            'Matching Observations',
            f"{classification_agreement['Agreement_Count']:,}"
        ),

        (
            'Disagreements',
            f"{classification_agreement['Disagreement_Count']:,}"
        )

    ])

    st.caption(
        'This diagnostic compares source classification with the '
        'combination of regulatory screening and positive surface '
        'water presence. Agreement is not independent validation, '
        'predictive accuracy or proof of illegal mining.'
    )

    st.dataframe(
        classification_relationship.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        classification_relationship,
        'GIERS_Authorization_Classification_Relationship.csv',
        key='regulatory_relationship_download'
    )


st.divider()

st.subheader('Regulatory and Environmental Overlap')


overlap_options = {
    'River_Regulatory_Overlap': 'River association',
    'Community_Regulatory_Overlap': 'Settlement proximity',
    'Water_Regulatory_Overlap': 'Surface water presence'
}


selected_overlap_indicators = st.multiselect(
    'Environmental overlap indicators',
    options=list(overlap_options),
    default=list(overlap_options),
    format_func=lambda indicator: overlap_options[indicator],
    key=giers_widget_key('regulatory_overlap_indicators')
)


overlap_measure = st.radio(
    'Overlap measurement',
    options=['Patch count', 'Disturbed area'],
    horizontal=True,
    key=giers_widget_key('regulatory_overlap_measure')
)


overlap_summary = regulatory_summary.loc[
    regulatory_summary['Indicator'].isin(
        selected_overlap_indicators
    )
].copy()


if overlap_summary.empty:

    st.info('Select at least one environmental overlap indicator.')

else:

    overlap_columns = {

        'Condition met': (
            'Positive_Patches'
            if overlap_measure == 'Patch count'
            else 'Positive_Area_ha'
        ),

        'Condition not met': (
            'Negative_Patches'
            if overlap_measure == 'Patch count'
            else 'Negative_Area_ha'
        ),

        'Unknown': (
            'Unknown_Patches'
            if overlap_measure == 'Patch count'
            else 'Unknown_Area_ha'
        )

    }

    overlap_figure = go.Figure()

    for status, measurement_column in overlap_columns.items():

        overlap_figure.add_trace(
            go.Bar(
                name=status,
                x=overlap_summary['Indicator'].map(overlap_options),
                y=overlap_summary[measurement_column],
                marker_color=EXPOSURE_COLOURS[status]
            )
        )

    overlap_figure.update_layout(
        barmode='stack',
        yaxis_title=(
            'Number of patches'
            if overlap_measure == 'Patch count'
            else 'Disturbed area (ha)'
        )
    )

    st.plotly_chart(
        apply_chart_theme(overlap_figure),
        width='stretch',
        key='regulatory_overlap_chart'
    )

    st.caption(
        'Overlap indicators are not mutually exclusive. '
        'A patch may satisfy multiple environmental conditions.'
    )


with st.expander('Regulatory indicator summary'):

    st.dataframe(
        regulatory_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        regulatory_summary,
        'GIERS_Regulatory_Indicator_Summary.csv',
        key='regulatory_indicator_download'
    )


st.divider()

st.subheader('Interactive Regulatory Map')


map_indicators = {
    'licence': 'Mining authorization',
    'Classification_Status': 'Source classification',
    **REGULATORY_INDICATORS
}


map_controls = st.columns(3)


with map_controls[0]:

    map_indicator = st.selectbox(
        'Regulatory map indicator',
        options=list(map_indicators),
        format_func=lambda indicator: map_indicators[indicator],
        key=giers_widget_key('regulatory_map_indicator')
    )


map_data = regulatory_patches.copy()


if map_indicator == 'licence':

    map_data['Map_Status'] = (
        map_data['licence']
        .astype('string')
        .fillna(UNKNOWN_LABEL)
    )

    map_colours = authorization_colours

elif map_indicator == 'Classification_Status':

    map_data['Map_Status'] = map_data['Classification_Status']

    map_colours = classification_colours

else:

    map_data['Map_Status'] = exposure_status_labels(
        map_data[map_indicator]
    )

    map_colours = EXPOSURE_COLOURS


available_map_statuses = sorted(
    map_data['Map_Status'].unique().tolist()
)


with map_controls[1]:

    selected_map_statuses = st.multiselect(
        'Displayed categories',
        options=available_map_statuses,
        default=available_map_statuses,
        key=giers_widget_key(f'regulatory_map_status_{map_indicator}')
    )


with map_controls[2]:

    map_extent = st.radio(
        'Map extent',
        options=['Selected observations', 'Entire Ghana'],
        key=giers_widget_key('regulatory_map_extent')
    )


map_patches = map_data.loc[
    map_data['Map_Status'].isin(selected_map_statuses)
]


show_interactive_map = st.checkbox(
    'Display interactive regulatory map',
    value=False,
    key=giers_widget_key('show_regulatory_map')
)


if not show_interactive_map:

    st.caption(
        'Enable the interactive map to visualize '
        'the selected spatial observations.'
    )

elif map_patches.empty:

    st.info('No patches match the selected map categories.')

else:

    regulatory_map = build_regulatory_map(
        map_patches,
        national_boundary,
        'Map_Status',
        map_colours,
        map_extent
    )

    st_folium(
        regulatory_map,
        height=600,
        use_container_width=True,
        returned_objects=[],
        key=giers_widget_key('giers_regulatory_map')
    )


if selected_map_statuses:

    legend_columns = st.columns(
        min(len(selected_map_statuses), 3)
    )

    for index, status in enumerate(selected_map_statuses):

        colour = map_colours.get(
            status,
            COLOURS['unknown']
        )

        legend_columns[index % len(legend_columns)].markdown(
            f'<span style="color:{colour}">●</span> {status}',
            unsafe_allow_html=True
        )


st.caption(
    f'{len(map_patches):,} patches displayed. '
    'Map selections affect the map only.'
)


st.divider()

st.subheader('Dynamic District Regulatory Rankings')


ranking_controls = st.columns(3)


with ranking_controls[0]:

    ranking_condition = st.selectbox(
        'Regulatory condition',
        options=list(REGULATORY_INDICATORS),
        format_func=lambda indicator: REGULATORY_INDICATORS[indicator],
        key=giers_widget_key('regulatory_ranking_condition')
    )


ranking_indicators = {
    'Positive_Patches': 'Patches meeting condition',
    'Positive_Area_ha': 'Disturbed area meeting condition (ha)',
    'Exposure_Share_Pct': 'Share of assessed patches (%)',
    'Unknown_Patches': 'Patches with unknown information',
    'Information_Coverage_Pct': 'Information coverage (%)'
}


with ranking_controls[1]:

    ranking_indicator = st.selectbox(
        'Ranking indicator',
        options=list(ranking_indicators),
        format_func=lambda indicator: ranking_indicators[indicator],
        key=giers_widget_key('regulatory_ranking_indicator')
    )


with ranking_controls[2]:

    ranking_direction = st.radio(
        'Ranking direction',
        options=['Top', 'Bottom'],
        horizontal=True,
        key=giers_widget_key('regulatory_ranking_direction')
    )


district_regulatory_profile = summarize_regulatory_districts(
    regulatory_patches,
    ranking_condition
)


ranking_population = district_regulatory_profile.loc[
    district_regulatory_profile['Spatial_Unit'].ne(UNKNOWN_LABEL)
].dropna(
    subset=[ranking_indicator]
).copy()


if ranking_indicator in [
    'Positive_Patches',
    'Positive_Area_ha',
    'Exposure_Share_Pct'
]:

    minimum_assessed_patches = st.number_input(
        'Minimum assessed patches per district',
        min_value=1,
        value=1,
        step=1,
        key=giers_widget_key('regulatory_minimum_assessed')
    )

    ranking_population = ranking_population.loc[
        ranking_population['Known_Patches'].ge(
            minimum_assessed_patches
        )
    ]


if ranking_population.empty:

    st.info('No eligible districts match the ranking criteria.')

else:

    available_districts = len(ranking_population)

    ranking_quantity = (
        st.number_input(
            'Number of districts',
            min_value=1,
            max_value=available_districts,
            value=min(10, available_districts),
            step=1,
            key=giers_widget_key(f'regulatory_ranking_quantity_{available_districts}')
        )
        if available_districts > 1 else 1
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
        key=giers_widget_key('regulatory_ranking_page_size')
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
            key=giers_widget_key(f'regulatory_chart_page_{total_pages}')
        )
        if total_pages > 1 else 1
    )

    page_start = (int(chart_page) - 1) * page_size

    displayed_districts = ranked_districts.iloc[
        page_start:page_start + page_size
    ]

    ranking_figure = px.bar(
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
        title=f'{ranking_direction} {len(ranked_districts)} districts'
    )

    ranking_figure.update_yaxes(
        categoryorder='array',
        categoryarray=displayed_districts[
            'Spatial_Unit'
        ].iloc[::-1].tolist()
    )

    st.plotly_chart(
        apply_chart_theme(
            ranking_figure,
            height=max(
                350,
                len(displayed_districts) * 30 + 100
            )
        ),
        width='stretch',
        key='regulatory_district_ranking_chart'
    )

    st.caption(
        f'{available_districts:,} eligible districts | '
        f'Showing ranks {page_start + 1} to '
        f'{page_start + len(displayed_districts)} '
        f'of {len(ranked_districts):,} selected districts.'
    )

    with st.expander('Complete selected district ranking'):

        st.dataframe(
            ranked_districts.round(2),
            hide_index=True,
            width='stretch'
        )

        download_dataset(
            ranked_districts.assign(
                Regulatory_Indicator=ranking_condition,
                Ranking_Measure=ranking_indicator,
                Ranking_Direction=ranking_direction
            ),
            'GIERS_Regulatory_District_Ranking.csv',
            key='regulatory_ranking_download'
        )


with st.expander('Complete district regulatory profile'):

    st.dataframe(
        district_regulatory_profile.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        district_regulatory_profile.assign(
            Regulatory_Indicator=ranking_condition
        ),
        'GIERS_District_Regulatory_Profile.csv',
        key='regulatory_district_profile_download'
    )


st.divider()

st.subheader('Regulatory Verification and Information Review')


queue_controls = st.columns(3)


with queue_controls[0]:

    queue_indicator = st.selectbox(
        'Verification condition',
        options=list(REGULATORY_INDICATORS),
        format_func=lambda indicator: REGULATORY_INDICATORS[indicator],
        key=giers_widget_key('regulatory_queue_indicator')
    )


with queue_controls[1]:

    queue_statuses = st.multiselect(
        'Information states',
        options=['Condition met', 'Unknown'],
        default=['Condition met'],
        key=giers_widget_key('regulatory_queue_status')
    )


with queue_controls[2]:

    available_priorities = sorted(
        regulatory_patches['Monitoring_Priority']
        .dropna()
        .unique()
        .tolist()
    )

    selected_priorities = st.multiselect(
        'Monitoring priority',
        options=available_priorities,
        default=available_priorities,
        key=giers_widget_key('regulatory_queue_priority')
    )


queue_data = regulatory_patches.copy()

queue_data['Verification_Status'] = exposure_status_labels(
    queue_data[queue_indicator]
)


verification_queue = queue_data.loc[
    queue_data['Verification_Status'].isin(queue_statuses)
    & queue_data['Monitoring_Priority'].isin(selected_priorities)
].copy()


verification_queue = verification_queue.sort_values(
    ['Priority_Order', 'ERI_Lower_Bound', 'ha', 'id'],
    ascending=[True, False, False, True]
)


render_metric_cards([

    (
        'Patches for Review',
        f'{len(verification_queue):,}'
    ),

    (
        'Disturbed Area for Review',
        f"{verification_queue['ha'].sum():,.2f} ha"
    ),

    (
        'Identified Source Districts',
        f"{verification_queue['district'].nunique():,}"
    )

])


verification_columns = [
    'id',
    'district',
    'ha',
    'licence',
    'Classification_Status',
    'Verification_Status',
    'Monitoring_Priority',
    'ERI_Lower_Bound',
    'Primary_Intervention'
]


verification_export = verification_queue[
    verification_columns
].assign(
    Verification_Condition=queue_indicator
)


st.dataframe(
    verification_export.round(2),
    hide_index=True,
    width='stretch',
    height=400
)


download_dataset(
    verification_export,
    'GIERS_Regulatory_Verification_Queue.csv',
    key='regulatory_verification_download'
)


st.caption(
    'This queue supports further information collection and '
    'field verification. It is not a list of confirmed offenders.'
)


render_methodology_note(

    'Regulatory screening combines the no-licence and '
    'prospecting-only categories. Other authorization categories '
    'do not independently establish legal compliance. '

    'Source galamsey classifications are not verified ground truth. '

    'Classification agreement with regulatory and water indicators '
    'is a descriptive diagnostic, not independent evidence. '

    'Settlement overlap retains the baseline 1 km threshold. '
    'Surface water overlap retains the positive-water threshold. '

    'Unknown information is preserved. Percentage-based rankings '
    'use assessed observations as their denominator. '

    'District rankings use original source district identifiers. '
    'Verification queues preserve the existing monitoring priority '
    'framework and do not modify intervention tiers.'

)


render_footer()
