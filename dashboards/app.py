
import streamlit as st

from utils.data_loader import (
    load_patch_data,
    load_csv
)

from utils.ui_components import (

    configure_page,
    sidebar_branding,
    page_header,
    render_metric_cards,
    render_methodology_note,
    render_footer

)

from utils.ui_components import giers_widget_key


configure_page('Home')

sidebar_branding()


page_header(

    'GIERS',

    'Galamsey Intelligence and Environmental Risk System'

)


st.subheader(
    'Environmental Intelligence and Decision Support for Ghana'
)

st.write(

    'GIERS integrates disturbance monitoring, geospatial analytics, '

    'environmental risk assessment and resource allocation into '

    'a unified research and decision-support platform.'

)


try:

    national_patches = load_patch_data()

    monitored_rivers = load_csv('River Summary')

except Exception as application_error:

    st.error(f'Application data unavailable: {application_error}')

    st.stop()


reference_date = national_patches[
    'data_up_to'
].max().strftime('%d %B %Y')


st.info(

    f'Monitoring reference date: {reference_date} | '

    'Snapshot-based environmental intelligence'

)


render_metric_cards([

    (

        'Detected Disturbance Patches',

        f'{len(national_patches):,}'

    ),

    (

        'Total Disturbed Area',

        f"{national_patches['ha'].sum():,.2f} ha"

    ),

    (

        'Identified Districts',

        f"{national_patches['district'].nunique():,}"

    ),

    (

        'Monitored Rivers',

        f'{len(monitored_rivers):,}'

    )

])


st.divider()

st.subheader('Intelligence Modules')


application_modules = [

    (

        'National Overview',

        'National disturbance indicators, monitoring trends '

        'and geographical distribution.'

    ),

    (

        'Geospatial Intelligence',

        'Interactive disturbance maps, spatial clusters '

        'and environmental priority areas.'

    ),

    (

        'Environmental Exposure',

        'River associations, settlement proximity '

        'and surface water assessment.'

    ),

    (

        'Regulatory Intelligence',

        'Mining authorization profiles, regulatory screening '

        'and classification uncertainty.'

    ),

    (

        'Environmental Risk Assessment',

        'Composite environmental risk scores, monitoring '

        'priorities and information uncertainty.'

    ),

    (

        'Predictive Analytics',

        'Historical forecast evaluation and experimental '

        'disturbance forecasts for research purposes.'

    ),

    (

        'Decision Support',

        'Intervention recommendations, dynamic budgeting '

        'and environmental monitoring resource allocation.'

    )

]


for module_index in range(0, len(application_modules), 2):

    module_columns = st.columns(2)

    for module_column, module in zip(

        module_columns,

        application_modules[module_index:module_index + 2]

    ):

        with module_column:

            with st.container(border=True):

                st.markdown(f'#### {module[0]}')

                st.write(module[1])


st.caption(

    'Individual intelligence modules will become available '

    'through the application navigation as development progresses.'

)


render_methodology_note(

    'GIERS analyses detected disturbance patches within the '

    'available monitoring dataset. Original district identifiers '

    'are preserved separately from spatially derived administrative '

    'assignments. Environmental risk scores represent relative '

    'monitoring concern, not confirmed environmental damage. '

    'Budget simulations use illustrative cost assumptions, and '

    'experimental forecasts are restricted to research use.'

)


render_footer()
