
import streamlit as st

from utils.data_loader import (
    load_patch_data,
    load_monthly_trends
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
    UNKNOWN_LABEL
)

from utils.ui_components import giers_widget_key

from utils.visualizations import (
    summarize_disturbance,
    disturbance_ranking_chart,
    historical_disturbance_chart,
    disturbance_size_chart,
    dynamic_district_ranking_chart
)


configure_page('National Overview')

sidebar_branding()

page_header(
    'National Overview',
    'Executive intelligence on detected environmental disturbance in Ghana'
)


try:

    national_patches = load_patch_data()

    monthly_trends = load_monthly_trends()

except Exception as application_error:

    st.error(f'Unable to load analytical data: {application_error}')

    st.stop()


filtered_patches, selected_filters = filter_patch_data(
    national_patches,
    page_key='national_overview'
)


reference_date = national_patches[
    'data_up_to'
].max().strftime('%d %B %Y')


st.caption(
    f'Monitoring reference date: {reference_date}'
)


active_filter_count = sum(
    bool(selected_values)
    for selected_values in selected_filters.values()
)


if active_filter_count:

    st.info(
        f'Filtered analytical view: '
        f'{len(filtered_patches):,} of '
        f'{len(national_patches):,} patches selected.'
    )

else:

    st.caption('Analytical scope: Entire monitoring dataset')


st.subheader('Executive Indicators')


render_metric_cards([

    (
        'Detected Patches',
        f'{len(filtered_patches):,}'
    ),

    (
        'Disturbed Area',
        f"{filtered_patches['ha'].sum():,.2f} ha"
    ),

    (
        'Identified Source Districts',
        f"{filtered_patches['district'].nunique():,}"
    ),

    (
        'Robust Priority Patches',
        f"{filtered_patches['Monitoring_Priority'].eq('Robust Priority').sum():,}"
    )

])


selected_patch_share = (
    len(filtered_patches) / len(national_patches) * 100
)

selected_area_share = (
    filtered_patches['ha'].sum()
    / national_patches['ha'].sum() * 100
)


st.caption(
    f'Selected observations represent '
    f'{selected_patch_share:.2f}% of national patches and '
    f'{selected_area_share:.2f}% of national disturbed area.'
)


st.divider()

st.subheader('Historical Disturbance Monitoring')

st.caption(
    'National historical series — independent of snapshot filters.'
)


st.plotly_chart(
    historical_disturbance_chart(monthly_trends),
    width='stretch',
    key='national_historical_trends'
)


settled_months = monthly_trends[
    'settled'
].eq(True).sum()

provisional_months = monthly_trends[
    'settled'
].eq(False).sum()


st.caption(
    f'{len(monthly_trends)} monthly observations | '
    f'{settled_months} settled | '
    f'{provisional_months} provisional'
)


download_dataset(
    monthly_trends,
    'GIERS_National_Historical_Trends.csv',
    key='national_trend_download'
)


if filtered_patches.empty:

    st.warning(
        'No disturbance patches match the selected filters. '
        'Adjust the analytical filters to continue.'
    )

    render_footer()

    st.stop()


regional_summary = summarize_disturbance(
    filtered_patches,
    'Validated_Region'
)


district_summary = summarize_disturbance(
    filtered_patches,
    'district'
)


identified_district_summary = district_summary.loc[
    district_summary['district'].ne(UNKNOWN_LABEL)
].copy()


size_summary = summarize_disturbance(
    filtered_patches,
    'area_class'
)


st.divider()

st.subheader('Geographical Distribution')


regional_column, district_column = st.columns(2)


with regional_column:

    st.plotly_chart(
        disturbance_ranking_chart(
            regional_summary,
            'Validated_Region',
            'Disturbance by administrative region'
        ),
        width='stretch',
        key='national_regional_chart'
    )

    st.caption(
        'Regional assignments are derived from spatial '
        'integration with administrative boundaries.'
    )



with district_column:

    if identified_district_summary.empty:

        st.info(
            'No identified source districts are available '
            'within the selected observations.'
        )

    else:

        ranking_indicator = st.selectbox(
            'Ranking indicator',
            options=['Total_Area_ha', 'Patches'],
            format_func=lambda indicator: {
                'Total_Area_ha': 'Total disturbed area',
                'Patches': 'Number of disturbance patches'
            }[indicator],
            key=giers_widget_key('district_ranking_indicator')
        )

        ranking_direction = st.radio(
            'Ranking direction',
            options=['Top', 'Bottom'],
            horizontal=True,
            key=giers_widget_key('district_ranking_direction')
        )

        available_districts = len(identified_district_summary)

        quantity_key = 'district_ranking_quantity'

        if available_districts == 1:

            number_of_districts = 1

        else:

            if giers_widget_key(quantity_key) not in st.session_state:

                st.session_state[giers_widget_key(quantity_key)] = min(
                    10, available_districts
                )

            elif st.session_state[giers_widget_key(quantity_key)] > available_districts:

                st.session_state[giers_widget_key(quantity_key)] = available_districts

            number_of_districts = st.number_input(
                'Number of districts',
                min_value=1,
                max_value=available_districts,
                step=1,
                key=giers_widget_key(quantity_key)
            )

        st.plotly_chart(
            dynamic_district_ranking_chart(
                identified_district_summary,
                ranking_indicator,
                ranking_direction,
                int(number_of_districts)
            ),
            width='stretch',
            key='national_district_chart'
        )

        st.caption(
            f'{available_districts} identified districts '
            'available within the selected observations.'
        )

    st.caption(
        'District rankings use original source district '
        'identifiers. Unassigned observations are excluded '
        'from rankings but retained in national totals.'
    )


with st.expander('Regional analytical summary'):

    st.dataframe(
        regional_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        regional_summary,
        'GIERS_Regional_Disturbance_Summary.csv',
        key='national_regional_download'
    )


with st.expander('Complete district analytical summary'):

    st.dataframe(
        district_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        district_summary,
        'GIERS_District_Disturbance_Summary.csv',
        key='national_district_download'
    )


st.divider()

st.subheader('Disturbance Magnitude')


size_chart_column, size_table_column = st.columns([3, 2])


with size_chart_column:

    st.plotly_chart(
        disturbance_size_chart(size_summary),
        width='stretch',
        key='national_size_chart'
    )


with size_table_column:

    st.dataframe(
        size_summary.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        size_summary,
        'GIERS_Disturbance_Size_Summary.csv',
        key='national_size_download'
    )


st.divider()

st.subheader('Administrative Information Coverage')
st.caption('Coverage is based on validated administrative region and district assignments.')


missing_region_count = filtered_patches[
    'Validated_Region'
].isna().sum()

missing_district_count = filtered_patches[
    'district'
].isna().sum()

district_disagreement_count = filtered_patches[
    'District_Name_Status'
].eq('Name Review Required').sum()


render_metric_cards([

    (
        'Unassigned Regions',
        f'{missing_region_count:,}'
    ),

    (
        'Missing Source Districts',
        f'{missing_district_count:,}'
    ),

    (
        'District Assignment Disagreements',
        f'{district_disagreement_count:,}'
    )

])


render_methodology_note(

    'Detected disturbance patches are not confirmed illegal '
    'mining sites. Historical monthly areas represent '
    'monitoring estimates and must not be summed to estimate '
    'cumulative newly disturbed land. Provisional observations '
    'may be revised. The historical no-licence-to-mine indicator '
    'is retained as reported by the source. Regional summaries '
    'use spatially derived administrative assignments, while '
    'district rankings preserve original source identifiers. '
    'Unmatched observations remain in the analytical population. '
    'Robust priority indicates relative monitoring concern, '
    'not confirmed environmental damage.'

)


render_footer()
