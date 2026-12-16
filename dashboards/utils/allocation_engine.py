
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from itertools import accumulate
from bisect import bisect_right

import numpy as np
import pandas as pd


ALLOCATION_STRATEGIES = [
    'Risk-First',
    'Area-First',
    'District-Balanced'
]


ALLOCATION_COLOURS = {
    'Selected for Monitoring': '#287271',
    'Not Selected': '#94A3B8',
    'Administrative Verification Required': '#D4A44C'
}


def parse_decimal(value, parameter_name):

    try:

        decimal_value = Decimal(str(value).strip())

    except InvalidOperation:

        raise ValueError(f'{parameter_name} must be numeric.')

    if not decimal_value.is_finite():

        raise ValueError(f'{parameter_name} must be finite.')

    return decimal_value


def monetary_units(value, parameter_name):

    decimal_value = parse_decimal(value, parameter_name)

    if decimal_value < 0:

        raise ValueError(f'{parameter_name} cannot be negative.')

    return int(
        (decimal_value * 100).quantize(
            Decimal('1'),
            rounding=ROUND_HALF_UP
        )
    )


def prepare_allocation_orders(patch_data, allocation_rankings):

    required_patch_columns = [
        'id',
        'district',
        'ha',
        'Priority_Order',
        'ERI_Lower_Bound',
        'Targeted_Action_Count'
    ]

    required_ranking_columns = [
        'Strategy',
        'id',
        'Allocation_Order'
    ]

    for required_columns, source_data in [
        (required_patch_columns, patch_data),
        (required_ranking_columns, allocation_rankings)
    ]:

        missing_columns = [
            column for column in required_columns
            if column not in source_data.columns
        ]

        if missing_columns:

            raise ValueError(
                f'Missing allocation columns: {missing_columns}. '
                f'Available columns: {source_data.columns.tolist()}'
            )

    eligible_patches = patch_data.loc[
        patch_data['district'].notna()
    ].copy()

    allocation_rankings = allocation_rankings.copy()

    eligible_patches['id'] = eligible_patches['id'].astype('string')

    allocation_rankings['id'] = (
        allocation_rankings['id'].astype('string')
    )

    if (
        eligible_patches['id'].isna().any()
        or not eligible_patches['id'].is_unique
    ):

        raise ValueError('Invalid allocation candidate identifiers.')

    eligible_patches['Priority_Order'] = pd.to_numeric(
        eligible_patches['Priority_Order'],
        errors='raise'
    )

    if not eligible_patches['Priority_Order'].isin([1, 2, 3]).all():

        raise ValueError('Unrecognized intervention priority.')

    eligible_patches['Priority_Order'] = (
        eligible_patches['Priority_Order'].astype(int)
    )

    if allocation_rankings.duplicated(['Strategy', 'id']).any():

        raise ValueError('Duplicate allocation ranking records.')

    if set(allocation_rankings['Strategy']) != set(ALLOCATION_STRATEGIES):

        raise ValueError(
            'Unexpected allocation strategies: '
            f"{allocation_rankings['Strategy'].unique().tolist()}"
        )

    allocation_rankings['Allocation_Order'] = pd.to_numeric(
        allocation_rankings['Allocation_Order'],
        errors='raise'
    )

    strategy_orders = {}

    for strategy in ALLOCATION_STRATEGIES:

        strategy_ranking = allocation_rankings.loc[
            allocation_rankings['Strategy'].eq(strategy),
            ['id', 'Allocation_Order']
        ].sort_values('Allocation_Order')

        if set(strategy_ranking['id']) != set(eligible_patches['id']):

            raise ValueError(
                f'Allocation population mismatch for {strategy}.'
            )

        if strategy_ranking['Allocation_Order'].tolist() != list(
            range(1, len(eligible_patches) + 1)
        ):

            raise ValueError(
                f'Invalid allocation sequence for {strategy}.'
            )

        ordered_candidates = strategy_ranking.merge(
            eligible_patches,
            on='id',
            how='left',
            validate='one_to_one'
        )

        if not ordered_candidates[
            'Priority_Order'
        ].is_monotonic_increasing:

            raise ValueError(
                f'Intervention-tier precedence violated: {strategy}.'
            )

        strategy_orders[strategy] = ordered_candidates

    return strategy_orders


def restrict_allocation_scope(strategy_orders, selected_districts):

    if not selected_districts:

        return {
            strategy: candidates.copy()
            for strategy, candidates in strategy_orders.items()
        }

    return {
        strategy: candidates.loc[
            candidates['district'].isin(selected_districts)
        ].copy()
        for strategy, candidates in strategy_orders.items()
    }


def prepare_cost_profile(
    base_assessment_cost,
    fixed_programme_cost,
    tier_multipliers
):

    base_cost_units = monetary_units(
        base_assessment_cost,
        'Base assessment cost'
    )

    fixed_cost_units = monetary_units(
        fixed_programme_cost,
        'Fixed programme cost'
    )

    if base_cost_units <= 0:

        raise ValueError('Base assessment cost must be positive.')

    tier_cost_units = {}

    for tier in [1, 2, 3]:

        multiplier = parse_decimal(
            tier_multipliers[tier],
            f'Tier {tier} cost multiplier'
        )

        if multiplier <= 0:

            raise ValueError('Cost multipliers must be positive.')

        tier_cost_units[tier] = int(
            (Decimal(base_cost_units) * multiplier).quantize(
                Decimal('1'),
                rounding=ROUND_HALF_UP
            )
        )

        if tier_cost_units[tier] <= 0:

            raise ValueError(
                f'Tier {tier} assessment cost rounds to zero.'
            )

    return {
        'Base_Cost_Units': base_cost_units,
        'Fixed_Cost_Units': fixed_cost_units,
        'Tier_Cost_Units': tier_cost_units
    }


def percentage(numerator, denominator):

    return (
        100 * numerator / denominator
        if denominator > 0
        else np.nan
    )


def simulate_monitoring_allocation(
    ordered_candidates,
    available_budget,
    cost_profile,
    strategy
):

    budget_units = monetary_units(
        available_budget,
        'Available budget'
    )

    fixed_cost_units = cost_profile['Fixed_Cost_Units']

    candidate_cost_units = [
        cost_profile['Tier_Cost_Units'][int(tier)]
        for tier in ordered_candidates['Priority_Order']
    ]

    cumulative_cost_units = list(
        accumulate(candidate_cost_units)
    )

    assessment_budget_units = max(
        budget_units - fixed_cost_units,
        0
    )

    allocated_count = bisect_right(
        cumulative_cost_units,
        assessment_budget_units
    )

    allocated_patches = ordered_candidates.iloc[
        :allocated_count
    ].copy()

    variable_cost_units = (
        cumulative_cost_units[allocated_count - 1]
        if allocated_count > 0
        else 0
    )

    incurred_fixed_cost_units = (
        fixed_cost_units
        if allocated_count > 0
        else 0
    )

    allocated_budget_units = (
        variable_cost_units + incurred_fixed_cost_units
    )

    remaining_budget_units = (
        budget_units - allocated_budget_units
    )

    if allocated_count < len(ordered_candidates):

        next_assessment_cost_units = (
            candidate_cost_units[allocated_count]
            + (
                fixed_cost_units
                if allocated_count == 0
                else 0
            )
        )

    else:

        next_assessment_cost_units = None

    allocated_patches['Strategy'] = strategy

    allocated_patches['Scenario_Order'] = range(
        1,
        allocated_count + 1
    )

    allocated_patches['Assessment_Cost_GHS'] = [
        cost / 100
        for cost in candidate_cost_units[:allocated_count]
    ]

    allocated_patches['Cumulative_Programme_Cost_GHS'] = [
        (cost + fixed_cost_units) / 100
        for cost in cumulative_cost_units[:allocated_count]
    ]

    allocated_patches['Scenario_Budget_GHS'] = budget_units / 100

    allocated_patches['Scenario_Fixed_Cost_GHS'] = (
        fixed_cost_units / 100
    )

    allocated_patches['Scenario_Base_Assessment_Cost_GHS'] = (
        cost_profile['Base_Cost_Units'] / 100
    )

    tier_counts = allocated_patches[
        'Priority_Order'
    ].value_counts()

    eligible_tier_1 = ordered_candidates[
        'Priority_Order'
    ].eq(1).sum()

    summary = {
        'Strategy': strategy,
        'Budget_GHS': budget_units / 100,
        'Allocated_Patches': allocated_count,
        'Covered_Area_ha': allocated_patches['ha'].sum(),
        'Covered_Districts': allocated_patches['district'].nunique(),
        'Tier_1_Patches': int(tier_counts.get(1, 0)),
        'Tier_2_Patches': int(tier_counts.get(2, 0)),
        'Tier_3_Patches': int(tier_counts.get(3, 0)),
        'Mean_ERI_Lower_Bound': allocated_patches[
            'ERI_Lower_Bound'
        ].mean(),
        'Targeted_Actions_Covered': allocated_patches[
            'Targeted_Action_Count'
        ].sum(),
        'Variable_Assessment_Cost_GHS': variable_cost_units / 100,
        'Incurred_Fixed_Cost_GHS': incurred_fixed_cost_units / 100,
        'Allocated_Budget_GHS': allocated_budget_units / 100,
        'Unallocated_Budget_GHS': remaining_budget_units / 100,
        'Next_Assessment_Cost_GHS': (
            next_assessment_cost_units / 100
            if next_assessment_cost_units is not None
            else np.nan
        ),
        'Additional_Funding_For_Next_Assessment_GHS': (
            max(
                next_assessment_cost_units - remaining_budget_units,
                0
            ) / 100
            if next_assessment_cost_units is not None
            else np.nan
        ),
        'Budget_Utilization_Pct': percentage(
            allocated_budget_units,
            budget_units
        ),
        'Eligible_Patch_Coverage_Pct': percentage(
            allocated_count,
            len(ordered_candidates)
        ),
        'Eligible_Area_Coverage_Pct': percentage(
            allocated_patches['ha'].sum(),
            ordered_candidates['ha'].sum()
        ),
        'District_Coverage_Pct': percentage(
            allocated_patches['district'].nunique(),
            ordered_candidates['district'].nunique()
        ),
        'Eligible_Tier_1_Coverage_Pct': percentage(
            int(tier_counts.get(1, 0)),
            eligible_tier_1
        )
    }

    return summary, allocated_patches


def compare_allocation_strategies(
    strategy_orders,
    available_budget,
    cost_profile
):

    strategy_summaries = []

    strategy_plans = {}

    for strategy, ordered_candidates in strategy_orders.items():

        strategy_summary, strategy_plan = (
            simulate_monitoring_allocation(
                ordered_candidates,
                available_budget,
                cost_profile,
                strategy
            )
        )

        strategy_summaries.append(strategy_summary)

        strategy_plans[strategy] = strategy_plan

    return pd.DataFrame(strategy_summaries), strategy_plans


def calculate_funding_requirements(
    eligible_patches,
    cost_profile
):

    funding_requirements = []

    for maximum_tier, funding_scope in [
        (1, 'Tier 1'),
        (2, 'Tiers 1 and 2'),
        (3, 'All eligible patches')
    ]:

        required_patches = eligible_patches.loc[
            eligible_patches['Priority_Order'].le(maximum_tier)
        ]

        assessment_cost_units = sum(
            cost_profile['Tier_Cost_Units'][int(tier)]
            for tier in required_patches['Priority_Order']
        )

        fixed_cost_units = (
            cost_profile['Fixed_Cost_Units']
            if len(required_patches)
            else 0
        )

        funding_requirements.append({
            'Funding_Scope': funding_scope,
            'Required_Patches': len(required_patches),
            'Covered_Area_ha': required_patches['ha'].sum(),
            'Assessment_Cost_GHS': assessment_cost_units / 100,
            'Fixed_Cost_GHS': fixed_cost_units / 100,
            'Total_Funding_GHS': (
                assessment_cost_units + fixed_cost_units
            ) / 100
        })

    return pd.DataFrame(funding_requirements)


def summarize_district_allocation(
    eligible_patches,
    allocated_patches
):

    district_profile = eligible_patches.groupby(
        'district'
    ).agg(
        Eligible_Patches=('id', 'size'),
        Eligible_Area_ha=('ha', 'sum'),
        Eligible_Tier_1_Patches=(
            'Priority_Order',
            lambda priorities: priorities.eq(1).sum()
        )
    )

    allocated_profile = allocated_patches.groupby(
        'district'
    ).agg(
        Allocated_Patches=('id', 'size'),
        Covered_Area_ha=('ha', 'sum'),
        Allocated_Tier_1_Patches=(
            'Priority_Order',
            lambda priorities: priorities.eq(1).sum()
        ),
        Assessment_Cost_GHS=('Assessment_Cost_GHS', 'sum')
    )

    district_profile = district_profile.join(
        allocated_profile,
        how='left'
    )

    for column in allocated_profile.columns:

        district_profile[column] = (
            district_profile[column].fillna(0)
        )

    for column in [
        'Allocated_Patches',
        'Allocated_Tier_1_Patches'
    ]:

        district_profile[column] = (
            district_profile[column].astype(int)
        )

    district_profile['Unallocated_Patches'] = (
        district_profile['Eligible_Patches']
        - district_profile['Allocated_Patches']
    )

    district_profile['Patch_Coverage_Pct'] = (
        district_profile['Allocated_Patches']
        / district_profile['Eligible_Patches'] * 100
    )

    district_profile['Area_Coverage_Pct'] = (
        district_profile['Covered_Area_ha']
        / district_profile['Eligible_Area_ha'] * 100
    )

    return district_profile.reset_index()


def rank_allocation_districts(
    district_profile,
    ranking_metric,
    ranking_direction,
    ranking_quantity
):

    ranked_districts = district_profile.sort_values(
        [ranking_metric, 'district'],
        ascending=[ranking_direction == 'Bottom', True]
    ).head(ranking_quantity).reset_index(drop=True)

    ranked_districts.insert(
        0,
        'Rank',
        range(1, len(ranked_districts) + 1)
    )

    return ranked_districts


def evaluate_budget_sensitivity(
    strategy_orders,
    available_budget,
    cost_profile,
    budget_percentages
):

    baseline_budget_units = monetary_units(
        available_budget,
        'Available budget'
    )

    sensitivity_results = []

    for budget_percentage in sorted(set(budget_percentages)):

        scenario_budget = (
            Decimal(baseline_budget_units)
            * Decimal(str(budget_percentage))
            / Decimal(10000)
        )

        scenario_summary, _ = compare_allocation_strategies(
            strategy_orders,
            scenario_budget,
            cost_profile
        )

        scenario_summary['Budget_Percentage'] = budget_percentage

        sensitivity_results.append(scenario_summary)

    return pd.concat(
        sensitivity_results,
        ignore_index=True
    )
