
import math

import pandas as pd
import streamlit as st
import plotly.express as px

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
    RISK_COLOURS,
    PRIORITY_COLOURS,
    UNKNOWN_LABEL
)

from utils.ui_components import giers_widget_key

from utils.visualizations import apply_chart_theme

from utils.risk_engine import (
    RISK_DIMENSIONS,
    RISK_LABELS,
    extract_risk_thresholds,
    normalize_risk_weights,
    calculate_risk_scenario,
    summarize_risk_scenario,
    summarize_risk_districts,
    rank_risk_districts
)

from utils.spatial_maps import build_environmental_risk_map


configure_page('Environmental Risk Assessment')

sidebar_branding()

page_header(
    'Environmental Risk Assessment',
    'Interactive environmental risk modelling, '
    'uncertainty assessment and monitoring prioritization'
)


try:

    national_patches = load_patch_data()

    national_boundary = load_spatial('National Boundary')

    risk_thresholds = extract_risk_thresholds(
        load_csv('Environmental Risk Thresholds')
    )

    risk_sensitivity = load_csv('Risk Sensitivity Results')

except Exception as application_error:

    st.error(f'Unable to load risk data: {application_error}')

    st.stop()


filtered_patches, selected_filters = filter_patch_data(
    national_patches,
    page_key='risk_assessment'
)


if filtered_patches.empty:

    st.warning('No patches match the selected analytical filters.')

    render_footer()

    st.stop()


st.caption(
    'Sidebar risk-category filters refer to the original '
    'baseline assessment.'
)


st.subheader('Interactive Risk Scenario Configuration')


def reset_risk_weights():

    for dimension in RISK_DIMENSIONS:

        st.session_state[giers_widget_key(f'risk_weight_{dimension}')] = 25


st.button(
    'Reset to equal weights',
    on_click=reset_risk_weights,
    key=giers_widget_key('reset_risk_weights')
)


weight_columns = st.columns(4)

raw_weights = {}


for weight_column, (dimension, dimension_label) in zip(
    weight_columns,
    RISK_DIMENSIONS.items()
):

    with weight_column:

        raw_weights[dimension] = st.slider(
            dimension_label,
            min_value=1,
            max_value=100,
            value=25,
            step=1,
            key=giers_widget_key(f'risk_weight_{dimension}')
        )


scenario_weights = normalize_risk_weights(raw_weights)


render_metric_cards([
    (
        RISK_DIMENSIONS[dimension],
        f'{weight:.2%}'
    )
    for dimension, weight in scenario_weights.items()
])


st.caption(
    'Relative weights are automatically normalized to 100%. '
    'The national baseline classification thresholds remain fixed.'
)


with st.expander('Risk methodology and classification thresholds'):

    st.dataframe(
        risk_thresholds.rename('ERI_Threshold')
        .rename_axis('Threshold')
        .reset_index()
        .round(4),
        hide_index=True,
        width='stretch'
    )

    st.write(
        'Disturbance magnitude retains the 5.40 ha reference. '
        'Community exposure retains the 1 km reference. '
        'The original normalized risk dimensions are reused.'
    )


scenario_patches = calculate_risk_scenario(
    filtered_patches,
    raw_weights,
    risk_thresholds
)


st.divider()

st.subheader('Environmental Risk Intelligence Indicators')


baseline_mean_eri = scenario_patches['ERI_Score'].mean()

scenario_mean_eri = scenario_patches[
    'Scenario_ERI_Score'
].mean()


baseline_robust_count = (
    scenario_patches['Monitoring_Priority']
    .eq('Robust Priority')
    .sum()
)

scenario_robust_count = (
    scenario_patches['Scenario_Monitoring_Priority']
    .eq('Robust Priority')
    .sum()
)


risk_metric_columns = st.columns(4)


risk_metric_columns[0].metric(
    'Selected Patches',
    f'{len(scenario_patches):,}'
)

risk_metric_columns[1].metric(
    'Scenario Mean ERI',
    f'{scenario_mean_eri:.2f}',
    delta=f'{scenario_mean_eri - baseline_mean_eri:+.2f} ERI points',
    delta_color='off'
)

risk_metric_columns[2].metric(
    'Robust Priority Patches',
    f'{scenario_robust_count:,}',
    delta=f'{scenario_robust_count - baseline_robust_count:+,}',
    delta_color='off'
)

risk_metric_columns[3].metric(
    'Mean Information Coverage',
    f"{scenario_patches['Scenario_Risk_Information_Coverage_Pct'].mean():.2f}%"
)


render_metric_cards([

    (
        'Changed Risk Categories',
        f"{scenario_patches['Scenario_Category_Changed'].sum():,}"
    ),

    (
        'Changed Monitoring Priorities',
        f"{scenario_patches['Scenario_Priority_Changed'].sum():,}"
    ),

    (
        'Mean Uncertainty Width',
        f"{scenario_patches['Scenario_ERI_Uncertainty_Width'].mean():.2f}"
    )

])


st.caption(
    'Changes are measured relative to the original equal-weight '
    'risk assessment for the same selected observations.'
)


st.divider()

st.subheader('Baseline and Customized Scenario Comparison')


comparison_type = st.radio(
    'Comparison perspective',
    options=['Risk categories', 'Monitoring priorities'],
    horizontal=True,
    key=giers_widget_key('risk_comparison_type')
)


comparison_measure = st.radio(
    'Comparison measurement',
    options=['Patches', 'Total_Area_ha'],
    format_func=lambda measure: (
        'Patch count'
        if measure == 'Patches'
        else 'Disturbed area (ha)'
    ),
    horizontal=True,
    key=giers_widget_key('risk_comparison_measure')
)


if comparison_type == 'Risk categories':

    baseline_column = 'Risk_Category'

    scenario_column = 'Scenario_Risk_Category'

    comparison_categories = RISK_LABELS

else:

    baseline_column = 'Monitoring_Priority'

    scenario_column = 'Scenario_Monitoring_Priority'

    comparison_categories = [
        'Robust Priority',
        'Potential Priority',
        'Lower Priority'
    ]


comparison_summaries = []


for assessment_name, assessment_column in [
    ('Baseline', baseline_column),
    ('Customized Scenario', scenario_column)
]:

    assessment_summary = (
        scenario_patches.groupby(assessment_column)
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum')
        )
        .reindex(comparison_categories, fill_value=0)
        .rename_axis('Category')
        .reset_index()
    )

    assessment_summary['Assessment'] = assessment_name

    comparison_summaries.append(assessment_summary)


scenario_comparison = pd.concat(
    comparison_summaries,
    ignore_index=True
)


comparison_figure = px.bar(
    scenario_comparison,
    x='Category',
    y=comparison_measure,
    color='Assessment',
    barmode='group',
    category_orders={
        'Category': comparison_categories
    },
    color_discrete_map={
        'Baseline': '#94A3B8',
        'Customized Scenario': COLOURS['teal']
    },
    labels={
        'Patches': 'Number of patches',
        'Total_Area_ha': 'Disturbed area (ha)'
    }
)


st.plotly_chart(
    apply_chart_theme(comparison_figure, height=420),
    width='stretch',
    key='risk_scenario_comparison_chart'
)


transition_matrix = pd.crosstab(
    scenario_patches[baseline_column],
    scenario_patches[scenario_column]
).reindex(
    index=comparison_categories,
    columns=comparison_categories,
    fill_value=0
)


transition_figure = px.imshow(
    transition_matrix,
    text_auto=True,
    color_continuous_scale=[
        '#F5F8F6',
        '#287271',
        '#103D36'
    ],
    labels={
        'x': 'Customized scenario',
        'y': 'Baseline assessment',
        'color': 'Patches'
    },
    aspect='auto'
)


st.plotly_chart(
    apply_chart_theme(transition_figure, height=380),
    width='stretch',
    key='risk_transition_chart'
)


st.caption(
    'Diagonal cells represent unchanged classifications. '
    'Off-diagonal cells identify changes under the selected weights.'
)


with st.expander('Scenario comparison data'):

    st.dataframe(
        scenario_comparison.round(2),
        hide_index=True,
        width='stretch'
    )


st.divider()

st.subheader('Risk Uncertainty and Information Coverage')


stable_categories = (
    scenario_patches['Scenario_Risk_Category_Stable']
    .sum()
)


complete_information = (
    scenario_patches[
        list(RISK_DIMENSIONS)
    ].notna().all(axis=1).sum()
)


render_metric_cards([

    (
        'Complete Risk Information',
        f'{complete_information:,}'
    ),

    (
        'Stable Risk Categories',
        f'{stable_categories:,}'
    ),

    (
        'Uncertain Risk Categories',
        f'{len(scenario_patches) - stable_categories:,}'
    )

])


uncertainty_figure = px.histogram(
    scenario_patches,
    x='Scenario_ERI_Uncertainty_Width',
    color='Scenario_Risk_Category',
    category_orders={
        'Scenario_Risk_Category': RISK_LABELS
    },
    color_discrete_map=RISK_COLOURS,
    nbins=20,
    labels={
        'Scenario_ERI_Uncertainty_Width': 'Uncertainty width (ERI points)',
        'Scenario_Risk_Category': 'Scenario risk category'
    }
)


st.plotly_chart(
    apply_chart_theme(uncertainty_figure),
    width='stretch',
    key='risk_uncertainty_chart'
)


with st.expander('Explore individual patch uncertainty'):

    uncertainty_filter = st.radio(
        'Information review',
        options=[
            'All selected patches',
            'Incomplete risk information',
            'Uncertain risk categories'
        ],
        key=giers_widget_key('risk_uncertainty_filter')
    )

    uncertainty_patches = scenario_patches.copy()

    if uncertainty_filter == 'Incomplete risk information':

        uncertainty_patches = uncertainty_patches.loc[
            uncertainty_patches[
                list(RISK_DIMENSIONS)
            ].isna().any(axis=1)
        ]

    elif uncertainty_filter == 'Uncertain risk categories':

        uncertainty_patches = uncertainty_patches.loc[
            ~uncertainty_patches['Scenario_Risk_Category_Stable']
        ]

    uncertainty_columns = [
        'id',
        'district',
        'ha',
        'Scenario_ERI_Score',
        'Scenario_ERI_Lower_Bound',
        'Scenario_ERI_Upper_Bound',
        'Scenario_ERI_Uncertainty_Width',
        'Scenario_Risk_Information_Coverage_Pct',
        'Scenario_Minimum_Risk_Category',
        'Scenario_Maximum_Risk_Category'
    ]

    uncertainty_profile = (
        uncertainty_patches[uncertainty_columns]
        .sort_values(
            ['Scenario_ERI_Uncertainty_Width', 'id'],
            ascending=[False, True]
        )
    )

    st.dataframe(
        uncertainty_profile.round(2),
        hide_index=True,
        width='stretch',
        height=400
    )

    download_dataset(
        uncertainty_profile,
        'GIERS_Risk_Uncertainty_Profile.csv',
        key='risk_uncertainty_download'
    )


st.divider()

st.subheader('Geospatial Environmental Risk Intelligence')


map_indicators = {
    'Risk_Category': 'Baseline risk category',
    'Scenario_Risk_Category': 'Customized risk category',
    'Monitoring_Priority': 'Baseline monitoring priority',
    'Scenario_Monitoring_Priority': 'Customized monitoring priority',
    'Scenario_ERI_Uncertainty_Width': 'Risk uncertainty width',
    'Scenario_Risk_Information_Coverage_Pct': 'Information coverage'
}


map_controls = st.columns(2)


with map_controls[0]:

    map_indicator = st.selectbox(
        'Risk map indicator',
        options=list(map_indicators),
        index=1,
        format_func=lambda indicator: map_indicators[indicator],
        key=giers_widget_key('risk_map_indicator')
    )


with map_controls[1]:

    map_extent = st.radio(
        'Map extent',
        options=['Selected observations', 'Entire Ghana'],
        horizontal=True,
        key=giers_widget_key('risk_map_extent')
    )


map_patches = scenario_patches.copy()


if map_indicator in [
    'Risk_Category',
    'Scenario_Risk_Category',
    'Monitoring_Priority',
    'Scenario_Monitoring_Priority'
]:

    available_categories = sorted(
        map_patches[map_indicator]
        .dropna()
        .unique()
        .tolist()
    )

    displayed_categories = st.multiselect(
        'Displayed risk categories',
        options=available_categories,
        default=available_categories,
        key=giers_widget_key(f'risk_map_categories_{map_indicator}')
    )

    map_patches = map_patches.loc[
        map_patches[map_indicator].isin(displayed_categories)
    ]

    legend_colours = (
        RISK_COLOURS
        if map_indicator in [
            'Risk_Category',
            'Scenario_Risk_Category'
        ]
        else PRIORITY_COLOURS
    )

    for category in displayed_categories:

        colour = legend_colours.get(
            category,
            COLOURS['unknown']
        )

        st.markdown(
            f'<span style="color:{colour}">●</span> {category}',
            unsafe_allow_html=True
        )


show_risk_map = st.checkbox(
    'Display interactive risk map',
    value=False,
    key=giers_widget_key('show_environmental_risk_map')
)


if show_risk_map:

    if map_patches.empty:

        st.info('No observations match the selected map categories.')

    else:

        environmental_risk_map = build_environmental_risk_map(
            map_patches,
            national_boundary,
            map_indicator,
            map_extent
        )

        st_folium(
            environmental_risk_map,
            height=600,
            use_container_width=True,
            returned_objects=[],
            key=giers_widget_key('giers_environmental_risk_map')
        )


st.caption(
    f'{len(map_patches):,} observations match the map selections. '
    'Map-specific filters do not change the other analytical results.'
)


st.divider()

st.subheader('Dynamic District Risk Rankings')


district_risk_profile = summarize_risk_districts(
    scenario_patches
)


ranking_indicators = {
    'Scenario_Mean_ERI': 'Customized mean ERI',
    'Baseline_Mean_ERI': 'Baseline mean ERI',
    'Mean_ERI_Change': 'Mean ERI change',
    'Mean_ERI_Lower_Bound': 'Mean conservative ERI',
    'Robust_Priority_Patches': 'Robust priority patches',
    'Robust_Priority_Area_ha': 'Robust priority area (ha)',
    'Robust_Priority_Patch_Share_Pct': 'Robust priority patch share (%)',
    'Potential_Priority_Patches': 'Potential priority patches',
    'Mean_Uncertainty_Width': 'Mean uncertainty width',
    'Mean_Information_Coverage_Pct': 'Mean information coverage (%)',
    'Changed_Risk_Categories': 'Changed risk categories',
    'Changed_Monitoring_Priorities': 'Changed monitoring priorities'
}


ranking_controls = st.columns(3)


with ranking_controls[0]:

    ranking_indicator = st.selectbox(
        'District ranking indicator',
        options=list(ranking_indicators),
        format_func=lambda indicator: ranking_indicators[indicator],
        key=giers_widget_key('risk_ranking_indicator')
    )


with ranking_controls[1]:

    ranking_direction = st.radio(
        'Ranking direction',
        options=['Top', 'Bottom'],
        horizontal=True,
        key=giers_widget_key('risk_ranking_direction')
    )


with ranking_controls[2]:

    minimum_district_patches = st.number_input(
        'Minimum patches per district',
        min_value=1,
        value=1,
        step=1,
        key=giers_widget_key('risk_minimum_district_patches')
    )


ranking_population = district_risk_profile.loc[
    district_risk_profile['district'].ne(UNKNOWN_LABEL)
    & district_risk_profile['Total_Patches'].ge(
        minimum_district_patches
    )
].dropna(
    subset=[ranking_indicator]
)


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
            key=giers_widget_key(f'risk_ranking_quantity_{available_districts}')
        )
        if available_districts > 1 else 1
    )

    ranked_districts = rank_risk_districts(
        ranking_population,
        ranking_indicator,
        ranking_direction,
        int(ranking_quantity)
    )

    districts_per_page = st.selectbox(
        'Districts per chart page',
        options=[10, 25, 50],
        index=1,
        key=giers_widget_key('risk_ranking_page_size')
    )

    total_pages = math.ceil(
        len(ranked_districts) / districts_per_page
    )

    chart_page = (
        st.number_input(
            'Chart page',
            min_value=1,
            max_value=total_pages,
            value=1,
            step=1,
            key=giers_widget_key(f'risk_ranking_page_{total_pages}')
        )
        if total_pages > 1 else 1
    )

    page_start = (int(chart_page) - 1) * districts_per_page

    displayed_districts = ranked_districts.iloc[
        page_start:page_start + districts_per_page
    ]

    ranking_figure = px.bar(
        displayed_districts,
        x=ranking_indicator,
        y='district',
        orientation='h',
        hover_data=[
            'Rank',
            'Total_Patches',
            'Baseline_Mean_ERI',
            'Scenario_Mean_ERI',
            'Mean_Information_Coverage_Pct'
        ],
        labels={
            **ranking_indicators,
            'district': 'Source district'
        },
        color_discrete_sequence=[COLOURS['teal']],
        title=f'{ranking_direction} {len(ranked_districts)} districts'
    )

    ranking_figure.update_yaxes(
        categoryorder='array',
        categoryarray=displayed_districts[
            'district'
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
        key='risk_district_ranking_chart'
    )

    st.caption(
        f'{available_districts:,} eligible districts. '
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
                Ranking_Indicator=ranking_indicator,
                Ranking_Direction=ranking_direction,
                **{
                    f'Weight_{dimension}': weight
                    for dimension, weight in scenario_weights.items()
                }
            ),
            'GIERS_Customized_Risk_District_Ranking.csv',
            key='risk_ranking_download'
        )


with st.expander('Complete district environmental risk profile'):

    st.dataframe(
        district_risk_profile.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        district_risk_profile.assign(
            **{
                f'Weight_{dimension}': weight
                for dimension, weight in scenario_weights.items()
            }
        ),
        'GIERS_Customized_District_Risk_Profile.csv',
        key='risk_district_profile_download'
    )


st.caption(
    'District rankings exclude unidentified source districts. '
    'These observations remain in the complete analytical profile. '
    'A bottom-ranked district is not necessarily environmentally safe.'
)


st.divider()

st.subheader('National Risk Sensitivity Analysis')


sensitivity_indicators = {
    'Spearman_Correlation': 'Risk score rank correlation',
    'Priority_Jaccard_Similarity': 'Priority identification similarity',
    'Robust_Priority_Patches': 'Robust priority patches',
    'Robust_Priority_Area_ha': 'Robust priority area (ha)',
    'Potential_Priority_Patches': 'Potential priority patches',
    'Potential_Priority_Area_ha': 'Potential priority area (ha)'
}


sensitivity_indicator = st.selectbox(
    'Sensitivity comparison indicator',
    options=list(sensitivity_indicators),
    format_func=lambda indicator: sensitivity_indicators[indicator],
    key=giers_widget_key('risk_sensitivity_indicator')
)


sensitivity_figure = px.bar(
    risk_sensitivity.sort_values(sensitivity_indicator),
    x=sensitivity_indicator,
    y='Scenario',
    orientation='h',
    color_discrete_sequence=[COLOURS['teal']],
    labels=sensitivity_indicators
)


st.plotly_chart(
    apply_chart_theme(
        sensitivity_figure,
        height=max(420, len(risk_sensitivity) * 35 + 100)
    ),
    width='stretch',
    key='risk_sensitivity_chart'
)


st.caption(
    'These are the precomputed national sensitivity scenarios '
    'from Phase 10. They remain independent of current '
    'geographical filters and customized weights.'
)


with st.expander('National sensitivity analysis results'):

    st.dataframe(
        risk_sensitivity.round(4),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        risk_sensitivity,
        'GIERS_National_Risk_Sensitivity.csv',
        key='risk_sensitivity_download'
    )


st.divider()

st.subheader('Export Customized Risk Assessment')


st.caption('Risk exports distinguish validated administrative assignments from original spatial boundary membership. Region_Name represents spatial membership.')

scenario_export_columns = [
    'id',
    'district',
    'Region_Name',
    'Source_District',
    'Validated_Region',
    'District_Boundary_Name',
    'Regional_Agreement',
    'ha',
    *RISK_DIMENSIONS,
    'ERI_Score',
    'ERI_Lower_Bound',
    'ERI_Upper_Bound',
    'Risk_Category',
    'Monitoring_Priority'
]


scenario_export_columns += [
    column
    for column in scenario_patches.columns
    if column.startswith('Scenario_')
]


scenario_export = scenario_patches[
    scenario_export_columns
].assign(

    **{
        f'Weight_{dimension}': weight
        for dimension, weight in scenario_weights.items()
    },

    **risk_thresholds.to_dict()

)


download_dataset(
    scenario_export,
    'GIERS_Customized_Environmental_Risk_Assessment.csv',
    key='risk_scenario_download'
)


st.info(
    'Customized risk assessments are exploratory scenarios. '
    'The original intervention recommendations and resource '
    'allocation framework remain unchanged.'
)


render_methodology_note(

    'The Environmental Risk Index is a relative monitoring '
    'indicator, not a probability of environmental harm. '

    'Scenario weights are normalized automatically. '

    'National baseline classification thresholds remain fixed. '

    'Missing dimensions are excluded from the point estimate '
    'but retained in deterministic uncertainty bounds. '

    'Information coverage represents available dimension weight. '

    'The risk map represents detected patch locations rather '
    'than complete disturbance footprints. '

    'Customized scenarios do not modify baseline risk scores, '
    'intervention tiers or resource allocation rankings.'

)


render_footer()
