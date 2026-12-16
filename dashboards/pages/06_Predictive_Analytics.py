
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from utils.data_loader import (
    load_csv,
    load_monthly_trends
)

from utils.ui_components import (
    configure_page,
    sidebar_branding,
    page_header,
    render_metric_cards,
    download_dataset,
    render_methodology_note,
    render_footer,
    COLOURS
)

from utils.ui_components import giers_widget_key

from utils.visualizations import apply_chart_theme

from utils.predictive_engine import (
    standardize_performance_data,
    available_performance_metrics,
    identify_naive_model,
    calculate_relative_mae_skill,
    rank_forecasting_models,
    prepare_experimental_forecasts,
    filter_predictive_period
)


configure_page('Predictive Analytics')

sidebar_branding()

page_header(
    'Predictive Analytics',
    'National disturbance forecasting, model evaluation '
    'and experimental predictive intelligence'
)


try:

    model_performance = standardize_performance_data(
        load_csv('Forecast Model Performance')
    )

    horizon_performance = standardize_performance_data(
        load_csv('Forecast Horizon Performance'),
        horizon_specific=True
    )

    experimental_forecasts = prepare_experimental_forecasts(
        load_csv('Experimental Forecasts')
    )

    monthly_trends = load_monthly_trends()

except Exception as application_error:

    st.error(f'Unable to load predictive data: {application_error}')

    st.stop()


st.warning(
    'Research-only forecasting module. These forecasts are '
    'experimental and are not approved for operational deployment, '
    'enforcement decisions or resource allocation.'
)


best_mae_model = model_performance.sort_values(
    ['MAE', 'Model']
).iloc[0]

settled_months = monthly_trends['settled'].eq(True).sum()

provisional_months = monthly_trends['settled'].eq(False).sum()

future_forecasts = experimental_forecasts.loc[
    experimental_forecasts['Forecast_Type']
    .eq('Experimental Future Forecast')
]


st.subheader('Predictive Intelligence Indicators')


render_metric_cards([

    (
        'Models Evaluated',
        f'{len(model_performance):,}'
    ),

    (
        'Settled Historical Months',
        f'{settled_months:,}'
    ),

    (
        'Provisional Historical Months',
        f'{provisional_months:,}'
    ),

    (
        'Experimental Forecast Months',
        f"{future_forecasts['month'].nunique():,}"
    )

])


render_metric_cards([

    (
        'Lowest-MAE Model',
        str(best_mae_model['Model'])
    ),

    (
        'Lowest MAE',
        f"{best_mae_model['MAE']:,.2f} ha"
    ),

    (
        'Deployment Status',
        'Research Only'
    )

])


st.caption(
    'Model performance refers to the original rolling-origin '
    'validation experiment, not an independent future test.'
)


st.divider()

st.subheader('Interactive Forecasting Model Comparison')


model_names = sorted(
    model_performance['Model'].unique().tolist()
)

naive_model = identify_naive_model(model_names)


reference_model = st.selectbox(
    'Reference model for relative MAE comparison',
    options=model_names,
    index=(
        model_names.index(naive_model)
        if naive_model is not None
        else None
    ),
    placeholder='Select the reference model',
    key=giers_widget_key('predictive_reference_model')
)


if reference_model is not None:

    comparison_performance = calculate_relative_mae_skill(
        model_performance,
        reference_model
    )

    best_relative_skill = comparison_performance[
        'Relative_MAE_Skill_Pct'
    ].max()

    st.metric(
        'Best MAE improvement relative to reference',
        (
            f'{best_relative_skill:.2f}%'
            if pd.notna(best_relative_skill)
            else 'Undefined'
        )
    )

    st.caption(
        f'Reference model: {reference_model}. '
        'Positive values indicate lower MAE than the reference. '
        'Negative values indicate higher MAE.'
    )

else:

    comparison_performance = model_performance.copy()

    st.info(
        'Select a reference model to calculate relative MAE improvement.'
    )


selected_models = st.multiselect(
    'Models included in comparison',
    options=model_names,
    default=model_names,
    key=giers_widget_key('predictive_comparison_models')
)


selected_performance = comparison_performance.loc[
    comparison_performance['Model'].isin(selected_models)
].copy()


metric_definitions = available_performance_metrics(
    comparison_performance
)


ranking_controls = st.columns(2)


with ranking_controls[0]:

    ranking_metric = st.selectbox(
        'Model ranking metric',
        options=list(metric_definitions),
        format_func=lambda metric: metric_definitions[metric][0],
        key=giers_widget_key('predictive_ranking_metric')
    )


with ranking_controls[1]:

    ranking_direction = st.radio(
        'Ranking direction',
        options=['Top', 'Bottom'],
        format_func=lambda direction: (
            'Top — best performance'
            if direction == 'Top'
            else 'Bottom — worst performance'
        ),
        horizontal=True,
        key=giers_widget_key('predictive_ranking_direction')
    )


ranking_population = selected_performance.dropna(
    subset=[ranking_metric]
)


if ranking_population.empty:

    st.info('No eligible models match the selected comparison.')

else:

    available_models = len(ranking_population)

    ranking_quantity = (
        st.number_input(
            'Number of models',
            min_value=1,
            max_value=available_models,
            value=available_models,
            step=1,
            key=giers_widget_key(f'predictive_ranking_quantity_{available_models}')
        )
        if available_models > 1 else 1
    )

    ranked_models = rank_forecasting_models(
        ranking_population,
        ranking_metric,
        ranking_direction,
        int(ranking_quantity)
    )

    ranking_figure = go.Figure(
        go.Bar(
            x=ranked_models[ranking_metric],
            y=ranked_models['Model'],
            orientation='h',
            marker_color=[
                COLOURS['gold']
                if model == reference_model
                else COLOURS['teal']
                for model in ranked_models['Model']
            ],
            customdata=ranked_models[['Dashboard_Rank']],
            hovertemplate=(
                'Model: %{y}<br>'
                'Selected rank: %{customdata[0]}<br>'
                'Metric value: %{x:,.4f}'
                '<extra></extra>'
            )
        )
    )

    ranking_figure.update_layout(
        xaxis_title=metric_definitions[ranking_metric][0],
        yaxis_title=None
    )

    ranking_figure.update_yaxes(
        categoryorder='array',
        categoryarray=ranked_models['Model'].iloc[::-1].tolist()
    )

    st.plotly_chart(
        apply_chart_theme(
            ranking_figure,
            height=max(350, len(ranked_models) * 42 + 100)
        ),
        width='stretch',
        key='predictive_model_ranking_chart'
    )

    st.caption(
        f'{len(ranked_models)} of {available_models} eligible models '
        'displayed. Rankings are based on the selected metric.'
    )

    with st.expander('Selected model ranking'):

        st.dataframe(
            ranked_models.round(4),
            hide_index=True,
            width='stretch'
        )

        download_dataset(
            ranked_models.assign(
                Ranking_Metric=ranking_metric,
                Ranking_Direction=ranking_direction,
                Reference_Model=reference_model
            ),
            'GIERS_Forecasting_Model_Ranking.csv',
            key='predictive_ranking_download'
        )


with st.expander('Selected model performance results'):

    st.dataframe(
        selected_performance.round(4),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        selected_performance.assign(
            Reference_Model=reference_model
        ),
        'GIERS_Forecasting_Model_Performance.csv',
        key='predictive_performance_download'
    )


st.divider()

st.subheader('Forecast Horizon Performance')


horizon_model_names = sorted(
    horizon_performance['Model'].unique().tolist()
)

available_horizons = sorted(
    horizon_performance['Horizon'].unique().tolist()
)

horizon_metrics = available_performance_metrics(
    horizon_performance
)


horizon_controls = st.columns(2)


with horizon_controls[0]:

    selected_horizon_models = st.multiselect(
        'Models for horizon comparison',
        options=horizon_model_names,
        default=[
            model for model in horizon_model_names
            if model in [best_mae_model['Model'], naive_model]
        ] or horizon_model_names[:1],
        key=giers_widget_key('predictive_horizon_models')
    )


with horizon_controls[1]:

    horizon_metric = st.selectbox(
        'Horizon evaluation metric',
        options=list(horizon_metrics),
        format_func=lambda metric: horizon_metrics[metric][0],
        key=giers_widget_key('predictive_horizon_metric')
    )


selected_horizons = st.multiselect(
    'Forecast horizons (months)',
    options=available_horizons,
    default=available_horizons,
    key=giers_widget_key('predictive_selected_horizons')
)


selected_horizon_performance = horizon_performance.loc[
    horizon_performance['Model'].isin(selected_horizon_models)
    & horizon_performance['Horizon'].isin(selected_horizons)
].sort_values(
    ['Model', 'Horizon']
)


if selected_horizon_performance.empty:

    st.info('Select at least one model and forecast horizon.')

else:

    horizon_figure = px.line(
        selected_horizon_performance,
        x='Horizon',
        y=horizon_metric,
        color='Model',
        markers=True,
        labels={
            'Horizon': 'Forecast horizon (months)',
            horizon_metric: horizon_metrics[horizon_metric][0]
        }
    )

    horizon_figure.update_xaxes(
        tickmode='array',
        tickvals=selected_horizons
    )

    st.plotly_chart(
        apply_chart_theme(horizon_figure, height=420),
        width='stretch',
        key='predictive_horizon_chart'
    )


with st.expander('Selected horizon performance results'):

    st.dataframe(
        selected_horizon_performance.round(4),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        selected_horizon_performance,
        'GIERS_Forecast_Horizon_Performance.csv',
        key='predictive_horizon_download'
    )


st.caption(
    'Horizon-specific performance describes historical validation '
    'errors at each evaluated forecast horizon.'
)


st.divider()

st.subheader('Historical Disturbance and Experimental Forecasts')


minimum_date = min(
    monthly_trends['month'].min(),
    experimental_forecasts['month'].min()
).date()

maximum_date = max(
    monthly_trends['month'].max(),
    experimental_forecasts['month'].max()
).date()


period_controls = st.columns(2)


with period_controls[0]:

    start_date = st.date_input(
        'Analysis start date',
        value=minimum_date,
        min_value=minimum_date,
        max_value=maximum_date,
        key=giers_widget_key('predictive_start_date')
    )


with period_controls[1]:

    end_date = st.date_input(
        'Analysis end date',
        value=maximum_date,
        min_value=minimum_date,
        max_value=maximum_date,
        key=giers_widget_key('predictive_end_date')
    )


forecast_types = [
    'Unsettled Historical Estimate',
    'Experimental Future Forecast'
]


selected_forecast_types = st.multiselect(
    'Displayed experimental forecast types',
    options=forecast_types,
    default=forecast_types,
    key=giers_widget_key('predictive_forecast_types')
)


display_controls = st.columns(3)


with display_controls[0]:

    show_settled = st.checkbox(
        'Settled historical observations',
        value=True,
        key=giers_widget_key('predictive_show_settled')
    )


with display_controls[1]:

    show_provisional = st.checkbox(
        'Provisional source observations',
        value=True,
        key=giers_widget_key('predictive_show_provisional')
    )


with display_controls[2]:

    show_uncertainty = st.checkbox(
        'Forecast uncertainty bounds',
        value=True,
        key=giers_widget_key('predictive_show_uncertainty')
    )


if start_date > end_date:

    st.error('The start date must not exceed the end date.')

    render_footer()

    st.stop()


selected_monthly_trends = filter_predictive_period(
    monthly_trends,
    start_date,
    end_date
)


selected_forecasts = filter_predictive_period(
    experimental_forecasts,
    start_date,
    end_date
)

selected_forecasts = selected_forecasts.loc[
    selected_forecasts['Forecast_Type'].isin(
        selected_forecast_types
    )
]


historical_visibility = (
    (
        selected_monthly_trends['settled'].eq(True)
        & show_settled
    )
    |
    (
        selected_monthly_trends['settled'].eq(False)
        & show_provisional
    )
)

displayed_monthly_trends = selected_monthly_trends.loc[
    historical_visibility
]


forecast_figure = go.Figure()


for settled_status, series_label, line_colour, line_style in [

    (
        True,
        'Settled historical observations',
        COLOURS['forest'],
        'solid'
    ),

    (
        False,
        'Provisional source observations',
        COLOURS['unknown'],
        'dash'
    )

]:

    historical_series = displayed_monthly_trends.loc[
        displayed_monthly_trends['settled'].eq(settled_status)
    ].sort_values('month')

    if not historical_series.empty:

        forecast_figure.add_trace(
            go.Scatter(
                x=historical_series['month'],
                y=historical_series['total_ha'],
                mode='lines+markers',
                name=series_label,
                line={
                    'color': line_colour,
                    'dash': line_style,
                    'width': 2
                },
                hovertemplate=(
                    '%{x|%b %Y}<br>'
                    'Disturbed area: %{y:,.2f} ha'
                    '<extra></extra>'
                )
            )
        )


forecast_colours = {
    'Unsettled Historical Estimate': '#D4A44C',
    'Experimental Future Forecast': '#B94D40'
}


for (model_name, forecast_type), forecast_series in (
    selected_forecasts.groupby(['Model', 'Forecast_Type'])
):

    forecast_series = forecast_series.sort_values('month')

    forecast_figure.add_trace(
        go.Scatter(
            x=forecast_series['month'],
            y=forecast_series['Forecast_ha'],
            mode='lines+markers',
            name=f'{model_name} — {forecast_type}',
            line={
                'color': forecast_colours[forecast_type],
                'dash': 'dot',
                'width': 2
            },
            error_y={
                'type': 'data',
                'symmetric': False,
                'array': (
                    forecast_series['Upper_Bound_ha']
                    - forecast_series['Forecast_ha']
                ),
                'arrayminus': (
                    forecast_series['Forecast_ha']
                    - forecast_series['Lower_Bound_ha']
                ),
                'visible': bool(
                    show_uncertainty
                    and forecast_series['Uncertainty_Available'].any()
                ),
                'thickness': 1.2,
                'width': 4
            },
            customdata=forecast_series[
                ['Lower_Bound_ha', 'Upper_Bound_ha']
            ].apply(
                lambda bounds: bounds.map(
                    lambda value: (
                        f'{value:,.2f} ha'
                        if pd.notna(value)
                        else 'Unavailable'
                    )
                )
            ),
            hovertemplate=(
                '%{x|%b %Y}<br>'
                'Estimate: %{y:,.2f} ha<br>'
                'Lower bound: %{customdata[0]}<br>'
                'Upper bound: %{customdata[1]}'
                '<extra></extra>'
            )
        )
    )


forecast_figure.update_layout(
    xaxis_title='Reference month',
    yaxis_title='Detected disturbance area (ha)',
    hovermode='x unified'
)


forecast_figure.update_xaxes(
    rangeslider_visible=True
)


if len(forecast_figure.data):

    st.plotly_chart(
        apply_chart_theme(forecast_figure, height=550),
        width='stretch',
        key='predictive_forecast_chart'
    )

else:

    st.info('No observations match the selected display settings.')


st.caption(
    'Provisional source observations and model-based historical '
    'estimates are distinct. Forecast error bars represent empirical '
    'validation-based uncertainty margins, not calibrated '
    '90% prediction intervals.'
)


with st.expander('Displayed historical disturbance data'):

    st.dataframe(
        displayed_monthly_trends.round(4),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        displayed_monthly_trends,
        'GIERS_Predictive_Historical_Trends.csv',
        key='predictive_historical_download'
    )


st.divider()

st.subheader('Experimental Forecast Intelligence')


if selected_forecasts.empty:

    st.info('No experimental forecasts match the selected period.')

else:

    forecast_profile = selected_forecasts.assign(
        Uncertainty_Width_ha=(
            selected_forecasts['Upper_Bound_ha']
            - selected_forecasts['Lower_Bound_ha']
        )
    )

    render_metric_cards([

        (
            'Selected Forecast Records',
            f'{len(forecast_profile):,}'
        ),

        (
            'Mean Available Uncertainty Width',
            (
                f"{forecast_profile['Uncertainty_Width_ha'].mean():,.2f} ha"
                if forecast_profile['Uncertainty_Available'].any()
                else 'Unavailable'
            )
        ),

        (
            'Forecast Issuance Date',
            ', '.join(
                forecast_profile['Forecast_Issuance_Date']
                .dt.strftime('%d %b %Y')
                .unique()
            )
        )

    ])

    st.dataframe(
        forecast_profile.round(2),
        hide_index=True,
        width='stretch'
    )

    download_dataset(
        forecast_profile,
        'GIERS_Experimental_Disturbance_Forecasts.csv',
        key='predictive_forecast_download'
    )


st.divider()

st.subheader('Predictive Model Reliability')


st.markdown(
    """
    | Evaluation consideration | Interpretation |
    |---|---|
    | Historical sample | Limited settled monthly observations |
    | Validation approach | Rolling-origin historical evaluation |
    | Benchmark comparison | Relative performance against a reference model |
    | Independent holdout | Not available |
    | Forecast uncertainty | Empirical historical error margins |
    | Deployment status | Research only |
    """
)


render_methodology_note(

    'The prediction target is national monthly detected disturbance '
    'area, not newly disturbed land or district-level mining activity. '

    'Monthly area observations must not be summed to estimate '
    'cumulative newly disturbed land. '

    'Provisional source observations were not treated as settled '
    'training targets. The reporting-delay assumption was a proxy, '
    'not a verified archive of historical data releases. '

    'Rolling-origin validation windows overlap and therefore do '
    'not provide fully independent evaluation observations. '

    'Relative MAE improvement is calculated against the selected '
    'reference model. Absolute bias measures bias magnitude. '

    'MASE uses the original training-scale normalization and '
    'should not be interpreted as the same-horizon benchmark skill. '

    'Forecast uncertainty margins were derived from historical '
    'absolute errors and are not calibrated prediction intervals. '

    'Dashboard controls explore precomputed results. They do not '
    'retrain forecasting models or produce new future forecasts.'

)


render_footer()
