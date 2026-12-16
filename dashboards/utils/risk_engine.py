
import numpy as np
import pandas as pd

from utils.ui_components import UNKNOWN_LABEL


RISK_DIMENSIONS = {
    'Disturbance_Magnitude': 'Disturbance magnitude',
    'River_Exposure': 'River exposure',
    'Community_Exposure': 'Community exposure',
    'Open_Water_Presence': 'Open water presence'
}

BASELINE_WEIGHTS = {
    dimension: 0.25
    for dimension in RISK_DIMENSIONS
}

RISK_LABELS = [
    'Low Risk',
    'Moderate Risk',
    'High Risk',
    'Very High Risk'
]

THRESHOLD_NAMES = [
    'Moderate_Risk_Threshold',
    'High_Risk_Threshold',
    'Very_High_Risk_Threshold'
]


def extract_risk_thresholds(threshold_data):

    threshold_column = next(
        (
            column for column in threshold_data.columns
            if set(THRESHOLD_NAMES).issubset(
                set(threshold_data[column].astype(str))
            )
        ),
        None
    )

    if threshold_column is None:
        raise ValueError('Baseline threshold identifiers not found.')

    thresholds = (
        threshold_data
        .set_index(threshold_column)
        .loc[THRESHOLD_NAMES, 'ERI_Threshold']
        .astype(float)
    )

    if not np.all(np.diff(thresholds.values) > 0):
        raise ValueError('Risk thresholds must be strictly increasing.')

    return thresholds


def normalize_risk_weights(raw_weights):

    scenario_weights = pd.Series(
        raw_weights,
        dtype=float
    ).reindex(list(RISK_DIMENSIONS))

    if (
        scenario_weights.isna().any()
        or not np.isfinite(scenario_weights).all()
        or scenario_weights.le(0).any()
    ):
        raise ValueError('All four risk weights must be positive.')

    return scenario_weights / scenario_weights.sum()


def classify_risk_scores(risk_scores, thresholds):

    return pd.cut(
        risk_scores,
        bins=[-np.inf, *thresholds.values, np.inf],
        labels=RISK_LABELS,
        right=False
    ).astype('string')


def calculate_risk_scenario(
    patch_data,
    raw_weights,
    thresholds
):

    scenario_patches = patch_data.copy()

    scenario_weights = normalize_risk_weights(raw_weights)

    normalized_dimensions = scenario_patches[
        list(RISK_DIMENSIONS)
    ].astype(float)

    if (
        normalized_dimensions.lt(0).any().any()
        or normalized_dimensions.gt(1).any().any()
    ):
        raise ValueError('Normalized dimensions must be within 0 and 1.')

    available_weight = (
        normalized_dimensions.notna()
        .mul(scenario_weights, axis=1)
        .sum(axis=1)
    )

    observed_contribution = (
        normalized_dimensions
        .mul(scenario_weights, axis=1)
        .sum(axis=1, min_count=1)
    )

    scenario_patches['Scenario_ERI_Score'] = (
        observed_contribution
        .div(available_weight.replace(0, np.nan))
        .mul(100)
        .clip(0, 100)
    )

    scenario_patches['Scenario_ERI_Lower_Bound'] = (
        observed_contribution.mul(100).clip(0, 100)
    )

    scenario_patches['Scenario_ERI_Upper_Bound'] = (
        (observed_contribution + 1 - available_weight)
        .mul(100)
        .clip(0, 100)
    )

    scenario_patches['Scenario_ERI_Uncertainty_Width'] = (
        scenario_patches['Scenario_ERI_Upper_Bound']
        - scenario_patches['Scenario_ERI_Lower_Bound']
    ).clip(lower=0)

    scenario_patches['Scenario_Risk_Information_Coverage_Pct'] = (
        available_weight.mul(100).clip(0, 100)
    )

    scenario_patches['Scenario_Risk_Category'] = (
        classify_risk_scores(
            scenario_patches['Scenario_ERI_Score'],
            thresholds
        )
    )

    scenario_patches['Scenario_Minimum_Risk_Category'] = (
        classify_risk_scores(
            scenario_patches['Scenario_ERI_Lower_Bound'],
            thresholds
        )
    )

    scenario_patches['Scenario_Maximum_Risk_Category'] = (
        classify_risk_scores(
            scenario_patches['Scenario_ERI_Upper_Bound'],
            thresholds
        )
    )

    scenario_patches['Scenario_Risk_Category_Stable'] = (
        scenario_patches['Scenario_Minimum_Risk_Category']
        .eq(scenario_patches['Scenario_Maximum_Risk_Category'])
    )

    high_risk_threshold = thresholds.loc[
        'High_Risk_Threshold'
    ]

    scenario_patches['Scenario_Monitoring_Priority'] = np.select(
        [
            scenario_patches['Scenario_ERI_Lower_Bound']
            .ge(high_risk_threshold),

            scenario_patches['Scenario_ERI_Upper_Bound']
            .ge(high_risk_threshold)
        ],
        [
            'Robust Priority',
            'Potential Priority'
        ],
        default='Lower Priority'
    )

    scenario_patches['Scenario_ERI_Change'] = (
        scenario_patches['Scenario_ERI_Score']
        - scenario_patches['ERI_Score']
    )

    scenario_patches['Scenario_Category_Changed'] = (
        scenario_patches['Scenario_Risk_Category']
        .ne(scenario_patches['Risk_Category'].astype('string'))
    )

    scenario_patches['Scenario_Priority_Changed'] = (
        scenario_patches['Scenario_Monitoring_Priority']
        .ne(scenario_patches['Monitoring_Priority'])
    )

    return scenario_patches


def summarize_risk_scenario(
    scenario_patches,
    grouping_column
):

    risk_summary = (
        scenario_patches.groupby(grouping_column)
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum'),
            Mean_ERI=('Scenario_ERI_Score', 'mean'),
            Mean_Information_Coverage_Pct=(
                'Scenario_Risk_Information_Coverage_Pct',
                'mean'
            )
        )
        .reset_index()
    )

    risk_summary['Patch_Share_Pct'] = (
        risk_summary['Patches']
        / len(scenario_patches) * 100
    )

    risk_summary['Area_Share_Pct'] = (
        risk_summary['Total_Area_ha']
        / scenario_patches['ha'].sum() * 100
    )

    return risk_summary


def summarize_risk_districts(scenario_patches):

    district_data = scenario_patches.assign(

        district=scenario_patches['district']
        .astype('string')
        .fillna(UNKNOWN_LABEL),

        Robust_Priority_Flag=(
            scenario_patches['Scenario_Monitoring_Priority']
            .eq('Robust Priority')
        ),

        Potential_Priority_Flag=(
            scenario_patches['Scenario_Monitoring_Priority']
            .eq('Potential Priority')
        )
    )

    district_data['Robust_Priority_Area_ha'] = (
        district_data['ha'].where(
            district_data['Robust_Priority_Flag'],
            0
        )
    )

    district_summary = (
        district_data.groupby('district')
        .agg(
            Total_Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum'),
            Baseline_Mean_ERI=('ERI_Score', 'mean'),
            Scenario_Mean_ERI=('Scenario_ERI_Score', 'mean'),
            Mean_ERI_Change=('Scenario_ERI_Change', 'mean'),
            Mean_ERI_Lower_Bound=(
                'Scenario_ERI_Lower_Bound', 'mean'
            ),
            Mean_ERI_Upper_Bound=(
                'Scenario_ERI_Upper_Bound', 'mean'
            ),
            Mean_Uncertainty_Width=(
                'Scenario_ERI_Uncertainty_Width', 'mean'
            ),
            Mean_Information_Coverage_Pct=(
                'Scenario_Risk_Information_Coverage_Pct', 'mean'
            ),
            Robust_Priority_Patches=(
                'Robust_Priority_Flag', 'sum'
            ),
            Potential_Priority_Patches=(
                'Potential_Priority_Flag', 'sum'
            ),
            Robust_Priority_Area_ha=(
                'Robust_Priority_Area_ha', 'sum'
            ),
            Changed_Risk_Categories=(
                'Scenario_Category_Changed', 'sum'
            ),
            Changed_Monitoring_Priorities=(
                'Scenario_Priority_Changed', 'sum'
            )
        )
        .reset_index()
    )

    district_summary['Robust_Priority_Patch_Share_Pct'] = (
        district_summary['Robust_Priority_Patches']
        / district_summary['Total_Patches'] * 100
    )

    return district_summary


def rank_risk_districts(
    district_summary,
    ranking_indicator,
    ranking_direction,
    ranking_quantity
):

    ranked_districts = (
        district_summary
        .dropna(subset=[ranking_indicator])
        .sort_values(
            [ranking_indicator, 'district'],
            ascending=[
                ranking_direction == 'Bottom',
                True
            ]
        )
        .head(ranking_quantity)
        .reset_index(drop=True)
    )

    ranked_districts.insert(
        0,
        'Rank',
        np.arange(1, len(ranked_districts) + 1)
    )

    return ranked_districts
