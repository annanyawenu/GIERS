
import re

import numpy as np
import pandas as pd


METRIC_DEFINITIONS = {
    'MAE': ('Mean absolute error (ha)', True),
    'RMSE': ('Root mean squared error (ha)', True),
    'MAPE': ('Mean absolute percentage error (%)', True),
    'MASE': ('Mean absolute scaled error', True),
    'Absolute_Bias': ('Absolute forecasting bias (ha)', True),
    'Relative_MAE_Skill_Pct': ('Relative MAE improvement (%)', False)
}


COLUMN_ALIASES = {
    'Model': [
        'Model', 'Model_Name', 'Forecast_Model', 'Method'
    ],

    'Horizon': [
        'Horizon', 'Forecast_Horizon', 'Horizon_Months',
        'Forecast_Horizon_Months', 'Forecast_Step'
    ],

    'MAE': [
        'MAE', 'MAE_ha', 'Mean_MAE', 'Mean_MAE_ha',
        'Mean_Absolute_Error', 'Mean_Absolute_Error_ha'
    ],

    'RMSE': [
        'RMSE', 'RMSE_ha', 'Mean_RMSE', 'Mean_RMSE_ha',
        'Root_Mean_Squared_Error'
    ],

    'MAPE': [
        'MAPE', 'MAPE_Pct', 'MAPE_Percent',
        'Mean_MAPE', 'Mean_MAPE_Pct'
    ],

    'MASE': [
        'MASE', 'Mean_MASE', 'Mean_Absolute_Scaled_Error'
    ],

    'Bias': [
        'Bias', 'Bias_ha', 'Mean_Bias', 'Mean_Bias_ha',
        'Mean_Error', 'Mean_Error_ha', 'Forecast_Bias_ha'
    ]
}


def normalize_column_name(column_name):

    return re.sub(
        r'[^a-z0-9]',
        '',
        str(column_name).lower()
    )


def standardize_performance_data(
    performance_data,
    horizon_specific=False
):

    standardized_data = performance_data.copy()

    rename_columns = {}

    for canonical_name, aliases in COLUMN_ALIASES.items():

        normalized_aliases = {
            normalize_column_name(alias)
            for alias in aliases
        }

        matching_columns = [
            column
            for column in standardized_data.columns
            if normalize_column_name(column) in normalized_aliases
        ]

        if len(matching_columns) > 1:

            raise ValueError(
                f'Ambiguous columns for {canonical_name}: '
                f'{matching_columns}'
            )

        if matching_columns:

            rename_columns[matching_columns[0]] = canonical_name

    standardized_data = standardized_data.rename(
        columns=rename_columns
    )

    required_columns = ['Model', 'MAE']

    if horizon_specific:

        required_columns.append('Horizon')

    missing_columns = [
        column for column in required_columns
        if column not in standardized_data.columns
    ]

    if missing_columns:

        raise ValueError(
            f'Missing required columns: {missing_columns}. '
            f'Available columns: {performance_data.columns.tolist()}'
        )

    standardized_data['Model'] = (
        standardized_data['Model'].astype('string').str.strip()
    )

    if (
        standardized_data['Model'].isna().any()
        or standardized_data['Model'].eq('').any()
    ):

        raise ValueError('Missing forecasting model identifiers.')

    for metric in ['MAE', 'RMSE', 'MAPE', 'MASE', 'Bias']:

        if metric in standardized_data.columns:

            standardized_data[metric] = pd.to_numeric(
                standardized_data[metric],
                errors='raise'
            )

            metric_values = standardized_data[metric].dropna()

            if not np.isfinite(metric_values).all():

                raise ValueError(f'Non-finite values in {metric}.')

            if metric != 'Bias' and metric_values.lt(0).any():

                raise ValueError(f'Negative error values in {metric}.')

    if standardized_data['MAE'].isna().any():

        raise ValueError('Missing MAE values.')

    if 'Bias' in standardized_data.columns:

        standardized_data['Absolute_Bias'] = (
            standardized_data['Bias'].abs()
        )

    unique_keys = ['Model']

    if horizon_specific:

        standardized_data['Horizon'] = pd.to_numeric(
            standardized_data['Horizon'],
            errors='raise'
        )

        if (
            standardized_data['Horizon'].isna().any()
            or not np.isfinite(standardized_data['Horizon']).all()
            or standardized_data['Horizon'].le(0).any()
            or standardized_data['Horizon'].mod(1).ne(0).any()
        ):

            raise ValueError('Invalid forecast horizons.')

        standardized_data['Horizon'] = (
            standardized_data['Horizon'].astype(int)
        )

        unique_keys.append('Horizon')

    if standardized_data.duplicated(unique_keys).any():

        raise ValueError(
            f'Duplicate performance records for {unique_keys}.'
        )

    return standardized_data


def available_performance_metrics(performance_data):

    return {
        metric: definition
        for metric, definition in METRIC_DEFINITIONS.items()
        if metric in performance_data.columns
        and performance_data[metric].notna().any()
    }


def identify_naive_model(model_names):

    naive_aliases = {
        'naive',
        'naiveforecast',
        'naivebaseline',
        'naivemodel',
        'naivelastvalue',
        'naiveforecasting',
        'lastvalue',
        'lastobservation',
        'persistence',
        'persistencebaseline'
    }

    matching_models = [
        model for model in model_names
        if normalize_column_name(model) in naive_aliases
    ]

    return (
        matching_models[0]
        if len(matching_models) == 1
        else None
    )


def calculate_relative_mae_skill(
    model_performance,
    reference_model
):

    comparison_data = model_performance.copy()

    reference_mae = comparison_data.loc[
        comparison_data['Model'].eq(reference_model),
        'MAE'
    ]

    if len(reference_mae) != 1:

        raise ValueError('Reference model must identify one record.')

    reference_mae = float(reference_mae.iloc[0])

    if reference_mae <= 0:

        comparison_data['Relative_MAE_Skill_Pct'] = np.nan

    else:

        comparison_data['Relative_MAE_Skill_Pct'] = (
            1 - comparison_data['MAE'] / reference_mae
        ) * 100

    return comparison_data


def rank_forecasting_models(
    model_performance,
    ranking_metric,
    ranking_direction,
    ranking_quantity
):

    lower_is_better = METRIC_DEFINITIONS[ranking_metric][1]

    ascending_order = (
        lower_is_better
        if ranking_direction == 'Top'
        else not lower_is_better
    )

    ranked_models = (
        model_performance
        .dropna(subset=[ranking_metric])
        .sort_values(
            [ranking_metric, 'Model'],
            ascending=[ascending_order, True]
        )
        .head(ranking_quantity)
        .reset_index(drop=True)
    )

    ranked_models.insert(
        0,
        'Dashboard_Rank',
        np.arange(1, len(ranked_models) + 1)
    )

    return ranked_models


def prepare_experimental_forecasts(forecast_data):

    experimental_forecasts = forecast_data.copy()

    required_columns = [
        'month',
        'Forecast_ha',
        'Forecast_Type',
        'Lower_Bound_ha',
        'Upper_Bound_ha',
        'Model',
        'Forecast_Issuance_Date',
        'Deployment_Status'
    ]

    missing_columns = [
        column for column in required_columns
        if column not in experimental_forecasts.columns
    ]

    if missing_columns:

        raise ValueError(
            f'Missing forecast columns: {missing_columns}'
        )

    for date_column in ['month', 'Forecast_Issuance_Date']:

        experimental_forecasts[date_column] = pd.to_datetime(
            experimental_forecasts[date_column],
            errors='raise'
        )

        if experimental_forecasts[date_column].isna().any():

            raise ValueError(f'Missing dates in {date_column}.')

    for metric in [
        'Forecast_ha',
        'Lower_Bound_ha',
        'Upper_Bound_ha'
    ]:

        experimental_forecasts[metric] = pd.to_numeric(
            experimental_forecasts[metric],
            errors='raise'
        )

        available_values = experimental_forecasts[metric].dropna()

        if (
            not np.isfinite(available_values).all()
            or available_values.lt(0).any()
        ):

            raise ValueError(f'Invalid forecast values in {metric}.')

    if experimental_forecasts['Forecast_ha'].isna().any():

        raise ValueError('Missing forecast point estimates.')

    lower_bound_available = (
        experimental_forecasts['Lower_Bound_ha'].notna()
    )

    upper_bound_available = (
        experimental_forecasts['Upper_Bound_ha'].notna()
    )

    if lower_bound_available.ne(upper_bound_available).any():

        raise ValueError('Incomplete forecast uncertainty bound pairs.')

    uncertainty_available = (
        lower_bound_available & upper_bound_available
    )

    future_forecast_mask = (
        experimental_forecasts['Forecast_Type']
        .eq('Experimental Future Forecast')
    )

    if not uncertainty_available.loc[future_forecast_mask].all():

        raise ValueError(
            'Experimental future forecasts require uncertainty bounds.'
        )

    bounded_forecasts = experimental_forecasts.loc[
        uncertainty_available
    ]

    if not (
        bounded_forecasts['Lower_Bound_ha']
        .le(bounded_forecasts['Forecast_ha'])
        & bounded_forecasts['Upper_Bound_ha']
        .ge(bounded_forecasts['Forecast_ha'])
    ).all():

        raise ValueError('Forecast uncertainty bounds are inconsistent.')

    experimental_forecasts['Uncertainty_Available'] = (
        uncertainty_available
    )

    if not experimental_forecasts['Deployment_Status'].eq(
        'Research Only'
    ).all():

        raise ValueError('Forecasts must retain research-only status.')

    valid_forecast_types = {
        'Unsettled Historical Estimate',
        'Experimental Future Forecast'
    }

    if not experimental_forecasts['Forecast_Type'].isin(
        valid_forecast_types
    ).all():

        raise ValueError('Unrecognized forecast type.')

    if experimental_forecasts.duplicated(
        ['Model', 'month']
    ).any():

        raise ValueError('Duplicate model-month forecast records.')

    return experimental_forecasts.sort_values(
        ['Model', 'month']
    ).reset_index(drop=True)


def filter_predictive_period(
    predictive_data,
    start_date,
    end_date
):

    return predictive_data.loc[
        predictive_data['month'].between(
            pd.Timestamp(start_date),
            pd.Timestamp(end_date)
        )
    ].copy()
