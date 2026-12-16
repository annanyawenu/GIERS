
import streamlit as st

from utils.data_loader import (
    DASHBOARD_DIR,
    dataframe_to_csv
)


COLOURS = {

    'forest': '#103D36',

    'teal': '#287271',

    'gold': '#D4A44C',

    'slate': '#243746',

    'background': '#F5F8F6',

    'risk_red': '#B94D40',

    'unknown': '#94A3B8'

}


RISK_COLOURS = {

    'Low Risk': '#42958B',

    'Moderate Risk': '#D4A44C',

    'High Risk': '#E67E45',

    'Very High Risk': '#B94D40'

}


PRIORITY_COLOURS = {

    'Robust Priority': '#B94D40',

    'Potential Priority': '#D4A44C',

    'Lower Priority': '#42958B'

}


UNKNOWN_LABEL = 'Unassigned / Unknown'


def configure_page(page_title):

    st.set_page_config(

        page_title=f'{page_title} | GIERS',

        page_icon='🌍',

        layout='wide',

        initial_sidebar_state='expanded'

    )

    st.html('\n<style>\n/* GIERS Responsive Numerical Metrics */\n\n[data-testid="stMetricValue"],\n[data-testid="stMetricValue"] div,\n[data-testid="stMetricValue"] span {\n    font-size: clamp(1.125rem, 2vw, 1.65rem) !important;\n    font-weight: 500 !important;\n    line-height: 1.25 !important;\n    white-space: normal !important;\n    overflow: visible !important;\n    text-overflow: clip !important;\n    overflow-wrap: anywhere !important;\n}\n\n[data-testid="stMetricLabel"],\n[data-testid="stMetricLabel"] p {\n    white-space: normal !important;\n    overflow-wrap: break-word !important;\n    text-overflow: clip !important;\n}\n\n[data-testid="stMetric"] {\n    min-width: 0 !important;\n}\n</style>\n')


def sidebar_branding():

    with st.sidebar:

        st.image(

            str(DASHBOARD_DIR / 'assets' / 'giers_brand_mark.svg'),

            width=64

        )

        st.markdown('### GIERS')

        st.caption(

            'Galamsey Intelligence and Environmental Risk System'

        )

        st.caption('Environmental Intelligence Platform')

        st.divider()

    st.sidebar.caption("NAVIGATION")
    st.sidebar.page_link('app.py', label='Home')
    st.sidebar.page_link('pages/01_National_Overview.py', label='National Overview')
    st.sidebar.page_link('pages/02_Geospatial_Intelligence.py', label='Geospatial Intelligence')
    st.sidebar.page_link('pages/03_Environmental_Exposure.py', label='Environmental Exposure')
    st.sidebar.page_link('pages/04_Regulatory_Intelligence.py', label='Regulatory Intelligence')
    st.sidebar.page_link('pages/05_Risk_Assessment.py', label='Risk Assessment')
    st.sidebar.page_link('pages/06_Predictive_Analytics.py', label='Predictive Analytics')
    st.sidebar.page_link('pages/07_Decision_Support.py', label='Decision Support')
    st.sidebar.divider()

    render_application_reset()









def page_header(title, description):

    st.title(title)

    st.caption(description)

    st.divider()


def render_metric_cards(metrics):

    metric_columns = st.columns(len(metrics))

    for metric_column, (label, value) in zip(

        metric_columns,

        metrics

    ):

        metric_column.metric(

            label=label,

            value=value

        )





def download_dataset(analytical_data, filename, key):

    st.download_button(

        label='Download analytical data',

        data=dataframe_to_csv(analytical_data),

        file_name=filename,

        mime='text/csv',

        key=key

    )


def render_methodology_note(message):

    with st.expander('Methodological notes and limitations'):

        st.write(message)


def render_footer():

    st.divider()

    st.caption(

        'GIERS | Galamsey Intelligence and Environmental Risk System'

    )

    st.caption(

        'Research and decision-support application. '

        'Detected disturbance does not constitute confirmation '

        'of illegal mining or environmental damage.'

    )


def giers_widget_key(original_key):

    generation = st.session_state.get(
        '_giers_reset_generation', 0
    )

    if generation == 0:
        return original_key

    return f'{original_key}__giers_reset_{generation}'


def reset_application_settings():

    st.session_state['_giers_reset_generation'] = (
        st.session_state.get('_giers_reset_generation', 0) + 1
    )

    st.session_state.pop('_giers_global_filters', None)

    st.session_state['_giers_reset_notice'] = True


def render_application_reset():

    st.html("""
    <style>

    .st-key-giers_reset_controls button {
        background-color: #103D36 !important;
        border: 1px solid #103D36 !important;
        border-radius: 8px !important;
        min-height: 46px !important;
        color: #D4A44C !important;
        transition: background-color 0.2s ease;
    }

    .st-key-giers_reset_controls button:hover {
        background-color: #287271 !important;
        border-color: #287271 !important;
    }

    .st-key-giers_reset_controls button span,
    .st-key-giers_reset_controls button
    [data-testid="stIconMaterial"] {
        color: #D4A44C !important;
        font-size: 28px !important;
    }

    .st-key-giers_reset_controls button:focus-visible {
        outline: 2px solid #D4A44C !important;
        outline-offset: 2px !important;
    }

    .st-key-giers_reset_controls
    [data-testid="stCaptionContainer"] {
        text-align: center;
    }

    div[data-baseweb="popover"] [role="listbox"],
    div[data-baseweb="popover"] [data-baseweb="menu"] {
        background-color: #FFFFFF !important;
        color: #243746 !important;
        max-height: 320px !important;
        overflow-y: auto !important;
    }

    div[data-baseweb="popover"] [role="option"] {
        background-color: #FFFFFF !important;
        color: #243746 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
        min-height: 36px !important;
        line-height: 1.4 !important;
    }

    div[data-baseweb="popover"] [role="option"]:hover,
    div[data-baseweb="popover"]
    [role="option"][aria-selected="true"] {
        background-color: #DCEAE3 !important;
        color: #103D36 !important;
    }

    div[data-baseweb="popover"] [role="option"] * {
        color: #243746 !important;
        white-space: normal !important;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] {
        width: 100% !important;
        min-width: 0 !important;
    }

    .st-key-giers_global_filter_controls
    [data-baseweb="tag"] {
        background-color: #DCEAE3 !important;
        color: #103D36 !important;
        max-width: 100% !important;
    }

    .st-key-giers_global_filter_controls
    [data-baseweb="tag"] span {
        color: #103D36 !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
    }

    </style>
    """)

    with st.sidebar.container(key='giers_reset_controls'):

        st.button(
            '',
            icon=':material/restart_alt:',
            key='giers_reset_all',
            width='stretch',
            on_click=reset_application_settings,
            help='Reset all GIERS application settings.'
        )

        st.caption(
            'Restore application-wide default settings.'
        )

    if st.session_state.pop('_giers_reset_notice', False):

        st.toast(
            'GIERS application settings restored.',
            icon=':material/check_circle:'
        )

    st.sidebar.divider()


def update_global_filter(column, widget_key):

    global_filters = dict(
        st.session_state.get('_giers_global_filters', {})
    )

    global_filters[column] = list(
        st.session_state[widget_key]
    )

    st.session_state['_giers_global_filters'] = global_filters


def filter_patch_data(patch_data, page_key):

    from utils.data_loader import load_patch_data

    filter_catalog = load_patch_data()

    filter_definitions = {
        'Validated_Region': 'Region',
        'district': 'District',
        'licence': 'Licence status',
        'Risk_Category': 'Environmental risk category',
        'area_class': 'Patch size category'
    }

    global_filters = dict(
        st.session_state.get('_giers_global_filters', {})
    )

    selected_filters = {}

    normalized_catalog = filter_catalog[
        list(filter_definitions)
    ].astype('string').fillna(UNKNOWN_LABEL)

    with st.sidebar.container(
        key='giers_global_filter_controls'
    ):

        st.subheader('Filters')


        for column, filter_label in filter_definitions.items():

            available_catalog = normalized_catalog

            if column == 'district':

                selected_regions = selected_filters.get(
                    'Validated_Region', []
                )

                if selected_regions:

                    available_catalog = normalized_catalog.loc[
                        normalized_catalog['Validated_Region'].isin(
                            selected_regions
                        )
                    ]

            available_options = sorted(
                available_catalog[column].unique().tolist()
            )

            saved_selection = [
                selected_value
                for selected_value in global_filters.get(column, [])
                if selected_value in available_options
            ]

            original_widget_key = (
                'allocation_selected_districts'
                if page_key == 'allocation'
                and column == 'district'
                else f'{page_key}_{column}'
            )

            widget_key = giers_widget_key(
                original_widget_key
            )

            st.session_state[widget_key] = saved_selection

            selected_values = st.multiselect(
                filter_label,
                options=available_options,
                key=widget_key,
                placeholder=f'Search or select {filter_label.lower()}',
                on_change=update_global_filter,
                args=(column, widget_key),
                width='stretch'
            )

            selected_filters[column] = list(selected_values)

            global_filters[column] = list(selected_values)

        st.caption(
            'Empty selections include all applicable observations.'
        )

    st.session_state['_giers_global_filters'] = global_filters

    filtered_patches = patch_data.copy()

    for column, selected_values in selected_filters.items():

        if selected_values:

            normalized_values = (
                filtered_patches[column]
                .astype('string')
                .fillna(UNKNOWN_LABEL)
            )

            filtered_patches = filtered_patches.loc[
                normalized_values.isin(selected_values)
            ].copy()

    return filtered_patches, selected_filters
