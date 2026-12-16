
import numpy as np
import pandas as pd


EXPOSURE_INDICATORS = {
    'River_Exposure': 'River association',
    'Settlement_Exposure': 'Settlement proximity',
    'Surface_Water_Exposure': 'Surface water presence',
    'Combined_Exposure': 'Combined environmental conditions'
}


EXPOSURE_COLOURS = {
    'Condition met': '#287271',
    'Condition not met': '#A7C8B6',
    'Unknown': '#94A3B8'
}


def prepare_river_associations(river_exposure, national_patches):

    if 'id' not in river_exposure.columns or len(river_exposure.columns) != 2:
        raise ValueError('Unexpected river association schema')

    river_column = next(
        column for column in river_exposure.columns
        if column != 'id'
    )

    river_associations = river_exposure.rename(
        columns={river_column: 'River'}
    ).copy()

    river_associations['id'] = (
        river_associations['id'].astype('string')
    )

    river_associations['River'] = (
        river_associations['River'].astype('string')
    )

    if river_associations.isna().any().any():
        raise ValueError('Missing river association identifiers')

    if river_associations.duplicated(['id', 'River']).any():
        raise ValueError('Duplicate patch-river associations')

    if not set(river_associations['id']).issubset(
        set(national_patches['id'])
    ):
        raise ValueError('Unrecognized river-associated patches')

    expected_identifiers = set(
        national_patches.loc[
            national_patches['river_associated'].eq(True),
            'id'
        ]
    )

    if set(river_associations['id']) != expected_identifiers:
        raise ValueError('River associations do not reconcile')

    return river_associations


def calculate_environmental_exposure(
    patch_data,
    river_associations,
    selected_rivers,
    settlement_threshold_km=1.0,
    water_threshold_pct=0.0,
    combination_rule='At least one condition'
):

    if settlement_threshold_km < 0:
        raise ValueError('Settlement threshold must be non-negative')

    if not 0 <= water_threshold_pct <= 100:
        raise ValueError('Water threshold must be between 0 and 100')

    exposure_patches = patch_data.copy()

    selected_associations = river_associations.loc[
        river_associations['River'].isin(selected_rivers)
    ]

    exposure_patches['River_Exposure'] = (
        exposure_patches['id']
        .isin(selected_associations['id'])
        .astype('boolean')
        .mask(exposure_patches['river_associated'].isna())
    )

    exposure_patches['Settlement_Exposure'] = (
        exposure_patches['near_km']
        .le(settlement_threshold_km)
        .astype('boolean')
        .mask(exposure_patches['near_km'].isna())
    )

    exposure_patches['Surface_Water_Exposure'] = (
        exposure_patches['open_water_share']
        .gt(water_threshold_pct / 100)
        .astype('boolean')
        .mask(exposure_patches['open_water_share'].isna())
    )

    river_condition = exposure_patches['River_Exposure']
    settlement_condition = exposure_patches['Settlement_Exposure']
    water_condition = exposure_patches['Surface_Water_Exposure']

    if combination_rule == 'At least one condition':

        exposure_patches['Combined_Exposure'] = (
            river_condition
            | settlement_condition
            | water_condition
        )

    elif combination_rule == 'All conditions':

        exposure_patches['Combined_Exposure'] = (
            river_condition
            & settlement_condition
            & water_condition
        )

    else:
        raise ValueError('Unsupported combination rule')

    exposure_patches['Estimated_Open_Water_ha'] = (
        exposure_patches['ha']
        * exposure_patches['open_water_share']
    )

    exposure_patches['Scenario_Settlement_Threshold_km'] = (
        settlement_threshold_km
    )

    exposure_patches['Scenario_Water_Threshold_Pct'] = (
        water_threshold_pct
    )

    exposure_patches['Scenario_Selected_Rivers'] = (
        '; '.join(sorted(selected_rivers))
    )

    exposure_patches['Scenario_Combination_Rule'] = combination_rule

    return exposure_patches


def exposure_statistics(exposure_patches, indicator):

    exposure_status = exposure_patches[indicator]

    positive = exposure_status.eq(True).fillna(False)
    negative = exposure_status.eq(False).fillna(False)
    unknown = exposure_status.isna()

    known_count = int(exposure_status.notna().sum())
    positive_count = int(positive.sum())
    total_count = len(exposure_patches)

    return {
        'Total_Patches': total_count,
        'Known_Patches': known_count,
        'Positive_Patches': positive_count,
        'Negative_Patches': int(negative.sum()),
        'Unknown_Patches': int(unknown.sum()),
        'Positive_Area_ha': exposure_patches.loc[
            positive, 'ha'
        ].sum(),
        'Negative_Area_ha': exposure_patches.loc[
            negative, 'ha'
        ].sum(),
        'Unknown_Area_ha': exposure_patches.loc[
            unknown, 'ha'
        ].sum(),
        'Exposure_Share_Pct': (
            positive_count / known_count * 100
            if known_count else np.nan
        ),
        'Information_Coverage_Pct': (
            known_count / total_count * 100
            if total_count else np.nan
        )
    }


def summarize_environmental_exposure(exposure_patches):

    return pd.DataFrame([
        {
            'Indicator': indicator,
            'Environmental_Condition': label,
            **exposure_statistics(exposure_patches, indicator)
        }
        for indicator, label in EXPOSURE_INDICATORS.items()
    ])


def summarize_river_exposure(
    exposure_patches,
    river_associations,
    selected_rivers
):

    selected_associations = river_associations.loc[
        river_associations['River'].isin(selected_rivers)
    ]

    river_patch_data = selected_associations.merge(
        exposure_patches[['id', 'ha', 'district', 'ERI_Score']],
        on='id',
        how='inner',
        validate='many_to_one'
    )

    river_summary = (
        river_patch_data.groupby('River')
        .agg(
            Patches=('id', 'nunique'),
            Total_Area_ha=('ha', 'sum'),
            Identified_Districts=('district', 'nunique'),
            Mean_ERI=('ERI_Score', 'mean')
        )
        .reindex(selected_rivers)
        .reset_index()
    )

    count_columns = ['Patches', 'Identified_Districts']

    river_summary[count_columns] = (
        river_summary[count_columns].fillna(0).astype(int)
    )

    river_summary['Total_Area_ha'] = (
        river_summary['Total_Area_ha'].fillna(0)
    )

    return river_summary


def summarize_district_exposure(exposure_patches, indicator):

    district_data = exposure_patches.assign(
        Spatial_Unit=exposure_patches['district']
        .astype('string')
        .fillna('Unassigned / Unknown')
    )

    return pd.DataFrame([
        {
            'Spatial_Unit': district,
            **exposure_statistics(district_patches, indicator)
        }
        for district, district_patches
        in district_data.groupby('Spatial_Unit')
    ])


def exposure_status_labels(exposure_status):

    return (
        exposure_status.astype('string')
        .map({
            'True': 'Condition met',
            'False': 'Condition not met'
        })
        .fillna('Unknown')
    )


def summarize_environmental_overlap(exposure_patches):

    overlap_data = exposure_patches.copy()

    condition_columns = [
        'River_Exposure',
        'Settlement_Exposure',
        'Surface_Water_Exposure'
    ]

    for column in condition_columns:

        overlap_data[column] = exposure_status_labels(
            overlap_data[column]
        )

    return (
        overlap_data.groupby(condition_columns)
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum')
        )
        .reset_index()
        .sort_values('Patches', ascending=False)
        .reset_index(drop=True)
    )
