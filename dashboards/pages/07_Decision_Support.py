
import pandas as pd
import streamlit as st
import plotly.express as px

from streamlit_folium import st_folium

from utils.data_loader import (
    load_csv,
    load_patch_data,
    load_spatial
)

from utils.ui_components import (
    configure_page,
    sidebar_branding,
    page_header,
    render_metric_cards,
    download_dataset,
    render_methodology_note,
    render_footer
)

from utils.ui_components import giers_widget_key
from utils.ui_components import filter_patch_data
from utils.data_loader import load_patch_data as _giers_load_patch_data

from utils.visualizations import apply_chart_theme

from utils.spatial_maps import build_resource_allocation_map

from utils.allocation_engine import (
    ALLOCATION_STRATEGIES,
    ALLOCATION_COLOURS,
    prepare_allocation_orders,
    restrict_allocation_scope,
    prepare_cost_profile,
    compare_allocation_strategies,
    calculate_funding_requirements,
    summarize_district_allocation,
    rank_allocation_districts,
    evaluate_budget_sensitivity,
    percentage
)


configure_page('Decision Support')

sidebar_branding()

page_header(
    'Decision Support and Resource Allocation',
    'Interactive monitoring budget simulation, intervention '
    'prioritization and environmental resource planning'
)


try:

    national_patches = load_patch_data()

    allocation_rankings = load_csv(
        'Allocation Strategy Rankings'
    )

    national_strategy_orders = prepare_allocation_orders(
        national_patches,
        allocation_rankings
    )

    administrative_queue = load_csv(
        'Administrative Verification Queue'
    )

    consolidated_recommendations = load_csv(
        'Consolidated Recommendations'
    )

except Exception as application_error:

    st.error(f'Unable to load allocation data: {application_error}')

    st.stop()


st.info(
    'This module simulates monitoring allocations using user-defined '
    'financial assumptions. Results are indicative planning scenarios, '
    'not approved budgets, enforcement orders or actual expenditure.'
)


st.subheader('Allocation Scope')


available_districts = sorted(
    national_patches['district'].dropna().unique().tolist()
)

giers_scoped_patches, selected_filters = filter_patch_data(_giers_load_patch_data(), 'allocation')
selected_districts = selected_filters.get('district', [])

giers_district_strategy_orders = (
    restrict_allocation_scope(national_strategy_orders, selected_districts)
)

giers_selected_patch_ids = set(
    giers_scoped_patches['id'].astype(str)
)

scoped_strategy_orders = {
    strategy: strategy_patches.loc[
        strategy_patches['id'].astype(str).isin(
            giers_selected_patch_ids
        )
    ].copy()
    for strategy, strategy_patches
    in giers_district_strategy_orders.items()
}

if scoped_strategy_orders['Risk-First'].empty:

    st.info(
        'No eligible allocation observations match '
        'the selected analytical filters.'
    )

    st.stop()

eligible_patches = scoped_strategy_orders['Risk-First']

st.caption(
    'Leaving the district selection empty includes all identified '
    'districts. Administratively unidentified patches are excluded '
    'from financial allocation and retained in a separate queue.'
)


render_metric_cards([

    (
        'Eligible Patches',
        f'{len(eligible_patches):,}'
    ),

    (
        'Eligible Disturbed Area',
        f"{eligible_patches['ha'].sum():,.2f} ha"
    ),

    (
        'Eligible Districts',
        f"{eligible_patches['district'].nunique():,}"
    ),

    (
        'Administrative Verification Queue',
        f'{len(administrative_queue):,}'
    )

])


st.divider()

st.subheader('Monitoring Budget and Cost Configuration')


financial_controls = st.columns(3)


with financial_controls[0]:

    available_budget = st.text_input(
        'Available monitoring budget (GHS)',
        value='1000000',
        key=giers_widget_key('allocation_budget')
    )


with financial_controls[1]:

    base_assessment_cost = st.text_input(
        'Base assessment cost per patch (GHS)',
        value='1000',
        key=giers_widget_key('allocation_base_cost')
    )


with financial_controls[2]:

    fixed_programme_cost = st.text_input(
        'Fixed programme overhead (GHS)',
        value='0',
        key=giers_widget_key('allocation_fixed_cost')
    )


st.caption(
    'Enter numeric amounts without currency symbols or commas. '
    'There is no predefined project budget ceiling.'
)


cost_multiplier_controls = st.columns(3)

tier_multipliers = {}


for tier, control_column in zip(
    [1, 2, 3],
    cost_multiplier_controls
):

    with control_column:

        tier_multipliers[tier] = st.text_input(
            f'Tier {tier} cost multiplier',
            value='1.0',
            key=giers_widget_key(f'allocation_tier_{tier}_multiplier')
        )


try:

    cost_profile = prepare_cost_profile(
        base_assessment_cost,
        fixed_programme_cost,
        tier_multipliers
    )

    strategy_comparison, strategy_plans = (
        compare_allocation_strategies(
            scoped_strategy_orders,
            available_budget,
            cost_profile
        )
    )

except (ValueError, ArithmeticError) as input_error:

    st.error(str(input_error))

    st.stop()


render_metric_cards([

    (
        f'Tier {tier} Assessment Cost',
        f"GHS {cost_profile['Tier_Cost_Units'][tier] / 100:,.2f}"
    )

    for tier in [1, 2, 3]

])


st.divider()

st.subheader('Dynamic Allocation Strategy')


selected_strategy = st.selectbox(
    'Monitoring allocation strategy',
    options=ALLOCATION_STRATEGIES,
    index=ALLOCATION_STRATEGIES.index('District-Balanced'),
    key=giers_widget_key('allocation_selected_strategy')
)

strategy_descriptions = {
    'Risk-First': (
        'Prioritizes the highest environmental risk lower bounds '
        'within each intervention tier.'
    ),
    'Area-First': (
        'Prioritizes the largest disturbed areas within each '
        'intervention tier.'
    ),
    'District-Balanced': (
        'Distributes monitoring opportunities across districts '
        'within each intervention tier.'
    )
}

st.caption(strategy_descriptions[selected_strategy])


selected_allocation = strategy_plans[selected_strategy]

selected_summary = strategy_comparison.loc[
    strategy_comparison['Strategy'].eq(selected_strategy)
].iloc[0]


def format_percentage(value):

    return (
        f'{value:,.2f}%'
        if pd.notna(value)
        else 'Not applicable'
    )


render_metric_cards([

    (
        'Allocated Patches',
        f"{selected_summary['Allocated_Patches']:,.0f}"
    ),

    (
        'Covered Disturbed Area',
        f"{selected_summary['Covered_Area_ha']:,.2f} ha"
    ),

    (
        'Covered Districts',
        f"{selected_summary['Covered_Districts']:,.0f}"
    ),

    (
        'Tier 1 Patches Allocated',
        f"{selected_summary['Tier_1_Patches']:,.0f}"
    )

])


render_metric_cards([

    (
        'Allocated Budget',
        f"GHS {selected_summary['Allocated_Budget_GHS']:,.2f}"
    ),

    (
        'Unallocated Budget',
        f"GHS {selected_summary['Unallocated_Budget_GHS']:,.2f}"
    ),

    (
        'Budget Utilization',
        format_percentage(
            selected_summary['Budget_Utilization_Pct']
        )
    ),

    (
        'Additional Funding for Next Assessment',
        (
            f"GHS {selected_summary['Additional_Funding_For_Next_Assessment_GHS']:,.2f}"
            if pd.notna(
                selected_summary[
                    'Additional_Funding_For_Next_Assessment_GHS'
                ]
            )
            else 'Fully funded'
        )
    )

])


render_metric_cards([

    (
        'Eligible Patch Coverage',
        format_percentage(
            selected_summary['Eligible_Patch_Coverage_Pct']
        )
    ),

    (
        'Eligible Tier 1 Coverage',
        format_percentage(
            selected_summary['Eligible_Tier_1_Coverage_Pct']
        )
    ),

    (
        'National Patch Coverage',
        format_percentage(
            percentage(
                len(selected_allocation),
                len(national_patches)
            )
        )
    ),

    (
        'National Area Coverage',
        format_percentage(
            percentage(
                selected_allocation['ha'].sum(),
                national_patches['ha'].sum()
            )
        )
    )

])


if selected_allocation.empty:

    st.warning(
        'The current budget cannot fund the first eligible assessment '
        'under the selected cost configuration.'
    )


st.caption(
    'Covered area refers to disturbed area associated with selected '
    'patches, not restored land or verified environmental improvement.'
)


st.divider()

st.subheader('Allocation Strategy Comparison')


comparison_metrics = {
    'Allocated_Patches': 'Allocated patches',
    'Covered_Area_ha': 'Covered disturbed area (ha)',
    'Covered_Districts': 'Covered districts',
    'Tier_1_Patches': 'Tier 1 patches allocated',
    'Eligible_Tier_1_Coverage_Pct': 'Eligible Tier 1 coverage (%)',
    'Mean_ERI_Lower_Bound': 'Mean ERI lower bound',
    'Targeted_Actions_Covered': 'Targeted actions covered',
    'Budget_Utilization_Pct': 'Budget utilization (%)',
    'Unallocated_Budget_GHS': 'Unallocated budget (GHS)'
}


comparison_metric = st.selectbox(
    'Strategy comparison indicator',
    options=list(comparison_metrics),
    format_func=lambda metric: comparison_metrics[metric],
    key=giers_widget_key('allocation_comparison_metric')
)


strategy_figure = px.bar(
    strategy_comparison,
    x='Strategy',
    y=comparison_metric,
    color='Strategy',
    labels={
        comparison_metric: comparison_metrics[comparison_metric]
    },
    color_discrete_map={
        'Risk-First': '#B94D40',
        'Area-First': '#D4A44C',
        'District-Balanced': '#287271'
    }
)

strategy_figure.update_layout(
    showlegend=False,
    xaxis_title=None
)

st.plotly_chart(
    apply_chart_theme(strategy_figure, height=400),
    width='stretch',
    key='allocation_strategy_comparison_chart'
)


with st.expander('Complete allocation strategy comparison'):

    st.dataframe(
        strategy_comparison.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        strategy_comparison,
        'GIERS_Allocation_Strategy_Comparison.csv',
        key='allocation_strategy_comparison_download'
    )


st.divider()

st.subheader('Intervention-Tier Allocation')


tier_allocation = pd.DataFrame({

    'Intervention_Tier': ['Tier 1', 'Tier 2', 'Tier 3'],

    'Eligible_Patches': [
        eligible_patches['Priority_Order'].eq(tier).sum()
        for tier in [1, 2, 3]
    ],

    'Allocated_Patches': [
        selected_allocation['Priority_Order'].eq(tier).sum()
        for tier in [1, 2, 3]
    ]

})

tier_allocation['Unallocated_Patches'] = (
    tier_allocation['Eligible_Patches']
    - tier_allocation['Allocated_Patches']
)

tier_figure = px.bar(
    tier_allocation,
    x='Intervention_Tier',
    y=['Allocated_Patches', 'Unallocated_Patches'],
    barmode='stack',
    color_discrete_sequence=['#287271', '#CBD5E1'],
    labels={
        'Intervention_Tier': 'Intervention tier',
        'value': 'Number of patches',
        'variable': 'Allocation status'
    }
)

st.plotly_chart(
    apply_chart_theme(tier_figure, height=380),
    width='stretch',
    key='allocation_tier_chart'
)


st.divider()

st.subheader('Spatial Resource Allocation')


st.caption(
    'Map controls change only the displayed locations. '
    'They do not change the financial allocation.'
)


show_allocation_map = st.checkbox(
    'Display interactive resource allocation map',
    value=False,
    key=giers_widget_key('allocation_show_map')
)


if show_allocation_map:

    map_statuses = st.multiselect(
        'Displayed allocation statuses',
        options=list(ALLOCATION_COLOURS),
        default=['Selected for Monitoring'],
        key=giers_widget_key('allocation_map_statuses')
    )

    map_extent = st.radio(
        'Map extent',
        options=['Selected observations', 'National extent'],
        horizontal=True,
        key=giers_widget_key('allocation_map_extent')
    )

    if map_statuses:

        national_boundary = load_spatial('National Boundary')

        allocation_map = build_resource_allocation_map(
            scoped_strategy_orders[selected_strategy],
            selected_allocation,
            administrative_queue,
            national_boundary,
            map_statuses,
            map_extent
        )

        st_folium(
            allocation_map,
            height=600,
            use_container_width=True,
            returned_objects=[],
            key=giers_widget_key('giers_resource_allocation_map')
        )

    else:

        st.info('Select at least one allocation status.')


st.divider()

st.subheader('District Resource Allocation Rankings')


district_allocation = summarize_district_allocation(
    eligible_patches,
    selected_allocation
)


district_metrics = {
    'Allocated_Patches': 'Allocated patches',
    'Covered_Area_ha': 'Covered disturbed area (ha)',
    'Allocated_Tier_1_Patches': 'Allocated Tier 1 patches',
    'Unallocated_Patches': 'Unallocated patches',
    'Patch_Coverage_Pct': 'Patch coverage (%)',
    'Area_Coverage_Pct': 'Area coverage (%)',
    'Assessment_Cost_GHS': 'Variable assessment cost (GHS)',
    'Eligible_Patches': 'Eligible patches'
}


ranking_controls = st.columns(3)


with ranking_controls[0]:

    district_ranking_metric = st.selectbox(
        'District ranking indicator',
        options=list(district_metrics),
        format_func=lambda metric: district_metrics[metric],
        key=giers_widget_key('allocation_district_ranking_metric')
    )


with ranking_controls[1]:

    district_ranking_direction = st.radio(
        'District ranking direction',
        options=['Top', 'Bottom'],
        horizontal=True,
        key=giers_widget_key('allocation_district_ranking_direction')
    )


with ranking_controls[2]:

    district_ranking_quantity = (
        st.number_input(
            'Number of districts',
            min_value=1,
            max_value=len(district_allocation),
            value=min(10, len(district_allocation)),
            step=1,
            key=giers_widget_key(f'allocation_district_quantity_{len(district_allocation)}')
        )
        if len(district_allocation) > 1
        else 1
    )


ranked_districts = rank_allocation_districts(
    district_allocation,
    district_ranking_metric,
    district_ranking_direction,
    int(district_ranking_quantity)
)


chart_page_size = st.selectbox(
    'Districts displayed per chart page',
    options=[10, 25, 50],
    index=0,
    key=giers_widget_key('allocation_district_chart_page_size')
)

chart_page_count = max(
    1,
    (len(ranked_districts) + chart_page_size - 1)
    // chart_page_size
)

chart_page = (
    st.number_input(
        'District chart page',
        min_value=1,
        max_value=chart_page_count,
        value=1,
        step=1,
        key=giers_widget_key(f'allocation_district_chart_page_{chart_page_count}')
    )
    if chart_page_count > 1
    else 1
)

displayed_districts = ranked_districts.iloc[
    (int(chart_page) - 1) * chart_page_size:
    int(chart_page) * chart_page_size
]


district_figure = px.bar(
    displayed_districts,
    x=district_ranking_metric,
    y='district',
    orientation='h',
    color_discrete_sequence=['#287271'],
    labels={
        district_ranking_metric:
            district_metrics[district_ranking_metric],
        'district': 'District'
    }
)

district_figure.update_yaxes(
    categoryorder='array',
    categoryarray=displayed_districts['district'].iloc[::-1].tolist()
)

st.plotly_chart(
    apply_chart_theme(
        district_figure,
        height=max(350, len(displayed_districts) * 30 + 100)
    ),
    width='stretch',
    key='allocation_district_ranking_chart'
)


with st.expander('Selected district rankings'):

    st.dataframe(
        ranked_districts.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        ranked_districts,
        'GIERS_Selected_District_Allocation_Rankings.csv',
        key='allocation_district_ranking_download'
    )


with st.expander('Complete district allocation profile'):

    st.dataframe(
        district_allocation.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        district_allocation,
        'GIERS_District_Resource_Allocation.csv',
        key='allocation_district_profile_download'
    )


st.caption(
    'District assessment costs exclude programme-wide overhead. '
    'A low allocation does not necessarily indicate low environmental risk.'
)


st.divider()

st.subheader('Dynamic Funding Requirements')


funding_requirements = calculate_funding_requirements(
    eligible_patches,
    cost_profile
)

funding_requirements['Funding_Gap_GHS'] = (
    funding_requirements['Total_Funding_GHS']
    - selected_summary['Budget_GHS']
).clip(lower=0)


render_metric_cards([

    (
        f"{funding_row['Funding_Scope']} Funding",
        f"GHS {funding_row['Total_Funding_GHS']:,.2f}"
    )

    for _, funding_row in funding_requirements.iterrows()

])


funding_figure = px.bar(
    funding_requirements,
    x='Funding_Scope',
    y='Total_Funding_GHS',
    color_discrete_sequence=['#287271'],
    labels={
        'Funding_Scope': 'Funding scope',
        'Total_Funding_GHS': 'Required funding (GHS)'
    }
)

funding_figure.add_hline(
    y=float(selected_summary['Budget_GHS']),
    line_dash='dash',
    line_color='#D4A44C',
    annotation_text='Available budget'
)

st.plotly_chart(
    apply_chart_theme(funding_figure, height=400),
    width='stretch',
    key='allocation_funding_requirements_chart'
)

with st.expander('Funding requirements and funding gaps'):

    st.dataframe(
        funding_requirements.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        funding_requirements,
        'GIERS_Dynamic_Funding_Requirements.csv',
        key='allocation_funding_requirements_download'
    )


st.caption(
    'Funding thresholds are cumulative alternatives, not amounts '
    'to be added together.'
)


st.divider()

st.subheader('Budget Sensitivity Analysis')


budget_percentages = st.multiselect(
    'Alternative budgets as percentages of the entered budget',
    options=[25, 50, 75, 100, 125, 150, 200, 300, 500],
    default=[50, 75, 100, 125, 150, 200],
    key=giers_widget_key('allocation_sensitivity_percentages')
)


sensitivity_metric = st.selectbox(
    'Sensitivity analysis indicator',
    options=list(comparison_metrics),
    format_func=lambda metric: comparison_metrics[metric],
    key=giers_widget_key('allocation_sensitivity_metric')
)


if budget_percentages:

    budget_sensitivity = evaluate_budget_sensitivity(
        scoped_strategy_orders,
        available_budget,
        cost_profile,
        budget_percentages
    )

    sensitivity_figure = px.line(
        budget_sensitivity.sort_values('Budget_GHS'),
        x='Budget_GHS',
        y=sensitivity_metric,
        color='Strategy',
        markers=True,
        labels={
            'Budget_GHS': 'Monitoring budget (GHS)',
            sensitivity_metric: comparison_metrics[sensitivity_metric]
        },
        color_discrete_map={
            'Risk-First': '#B94D40',
            'Area-First': '#D4A44C',
            'District-Balanced': '#287271'
        }
    )

    st.plotly_chart(
        apply_chart_theme(sensitivity_figure, height=450),
        width='stretch',
        key='allocation_budget_sensitivity_chart'
    )

    with st.expander('Dynamic budget sensitivity results'):

        st.dataframe(
            budget_sensitivity.round(2),
            hide_index=True,
            width='stretch'
        )

        download_dataset(
            budget_sensitivity,
            'GIERS_Dynamic_Budget_Sensitivity.csv',
            key='allocation_budget_sensitivity_download'
        )

else:

    st.info('Select alternative budget percentages.')


st.divider()

st.subheader('Operational Monitoring Plan')


monitoring_plan_columns = [
    'Scenario_Order',
    'id',
    'district',
    'lat',
    'lon',
    'ha',
    'Intervention_Tier',
    'Monitoring_Priority',
    'ERI_Lower_Bound',
    'Primary_Intervention',
    'Targeted_Actions',
    'Assessment_Cost_GHS',
    'Cumulative_Programme_Cost_GHS'
]

available_plan_columns = [
    column for column in monitoring_plan_columns
    if column in selected_allocation.columns
]

st.dataframe(
    selected_allocation[available_plan_columns].round(2),
    hide_index=True,
    width='stretch'
)


download_dataset(
    selected_allocation,
    'GIERS_Scenario_Monitoring_Plan.csv',
    key='allocation_monitoring_plan_download'
)


st.divider()

st.subheader('Administrative Verification Queue')


render_metric_cards([

    (
        'Patches Requiring Verification',
        f'{len(administrative_queue):,}'
    ),

    (
        'Associated Disturbed Area',
        f"{administrative_queue['ha'].sum():,.2f} ha"
    )

])


st.caption(
    'These national observations remain outside district-based '
    'allocation until their administrative locations are verified.'
)

with st.expander('Administrative verification records'):

    st.dataframe(
        administrative_queue,
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        administrative_queue,
        'GIERS_Administrative_Verification_Queue.csv',
        key='allocation_administrative_queue_download'
    )


st.divider()

st.subheader('Strategic Environmental Recommendations')


with st.expander('Consolidated intervention recommendations'):

    st.dataframe(
        consolidated_recommendations,
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        consolidated_recommendations,
        'GIERS_Strategic_Recommendations.csv',
        key='allocation_recommendations_download'
    )


render_methodology_note(

    'Resource allocation uses the original Phase 12 intervention '
    'tiers and allocation strategy rankings. '

    'District selections restrict the candidate population without '
    'changing the original relative strategy order. '

    'Assessment costs are rounded to the nearest pesewa. '

    'Fixed programme overhead is incurred only when at least '
    'one assessment is funded. '

    'The allocation engine follows a strict priority sequence and '
    'does not skip unaffordable higher-priority assessments. '

    'The cost configuration is illustrative and does not include '
    'verified travel costs, staffing constraints, accessibility, '
    'procurement requirements or field safety considerations. '

    'Experimental forecasts and temporary environmental risk scenarios '
    'are not used to determine operational monitoring allocations.'

)

render_footer()
