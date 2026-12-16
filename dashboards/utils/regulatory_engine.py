
import pandas as pd

from utils.environmental_engine import exposure_statistics

from utils.ui_components import UNKNOWN_LABEL


REGULATORY_INDICATORS = {
    'Regulatory_Screening': 'Regulatory screening',
    'Likely_Galamsey': 'Source-classified likely galamsey',
    'Classification_Unknown': 'Missing galamsey classification',
    'River_Regulatory_Overlap': 'Regulatory and river overlap',
    'Community_Regulatory_Overlap': 'Regulatory and settlement overlap',
    'Water_Regulatory_Overlap': 'Regulatory and surface water overlap'
}


def prepare_regulatory_data(patch_data):

    regulatory_patches = patch_data.copy()

    source_classification = (
        regulatory_patches['likely_galamsey']
        .astype('string')
        .str.strip()
        .str.lower()
    )

    unexpected_labels = (
        set(source_classification.dropna().unique())
        - {'yes', 'no'}
    )

    if unexpected_labels:
        raise ValueError(
            f'Unexpected galamsey labels: {unexpected_labels}'
        )

    regulatory_patches['Regulatory_Screening'] = (
        regulatory_patches['no_licence_or_prospecting']
        .astype('boolean')
    )

    regulatory_patches['Likely_Galamsey'] = (
        source_classification
        .map({'yes': True, 'no': False})
        .astype('boolean')
    )

    regulatory_patches['Classification_Unknown'] = (
        source_classification.isna().astype('boolean')
    )

    regulatory_patches['Classification_Status'] = (
        source_classification.map({
            'yes': 'Likely Galamsey',
            'no': 'Not Classified as Likely'
        }).fillna('Unknown')
    )

    regulatory_patches['River_Regulatory_Overlap'] = (
        regulatory_patches['regulatory_river_overlap']
        .astype('boolean')
    )

    regulatory_patches['Community_Regulatory_Overlap'] = (
        regulatory_patches['regulatory_community_overlap']
        .astype('boolean')
    )

    positive_water = (
        regulatory_patches['open_water_share']
        .gt(0)
        .astype('boolean')
        .mask(regulatory_patches['open_water_share'].isna())
    )

    regulatory_patches['Water_Regulatory_Overlap'] = (
        regulatory_patches['Regulatory_Screening']
        & positive_water
    ).mask(
        regulatory_patches['open_water_share'].isna()
    )

    return regulatory_patches


def summarize_regulatory_categories(
    regulatory_patches,
    grouping_column
):

    category_data = regulatory_patches.assign(
        Category=regulatory_patches[grouping_column]
        .astype('string')
        .fillna(UNKNOWN_LABEL)
    )

    category_summary = (
        category_data.groupby('Category')
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum')
        )
        .reset_index()
    )

    category_summary['Patch_Share_Pct'] = (
        category_summary['Patches']
        / len(regulatory_patches) * 100
    )

    category_summary['Area_Share_Pct'] = (
        category_summary['Total_Area_ha']
        / regulatory_patches['ha'].sum() * 100
    )

    return category_summary


def summarize_regulatory_indicators(regulatory_patches):

    return pd.DataFrame([
        {
            'Indicator': indicator,
            'Regulatory_Condition': label,
            **exposure_statistics(regulatory_patches, indicator)
        }
        for indicator, label in REGULATORY_INDICATORS.items()
    ])


def summarize_regulatory_districts(
    regulatory_patches,
    indicator
):

    district_data = regulatory_patches.assign(
        Spatial_Unit=regulatory_patches['district']
        .astype('string')
        .fillna(UNKNOWN_LABEL)
    )

    return pd.DataFrame([
        {
            'Spatial_Unit': district,
            'Total_Area_ha': district_patches['ha'].sum(),
            **exposure_statistics(district_patches, indicator)
        }
        for district, district_patches
        in district_data.groupby('Spatial_Unit')
    ])


def summarize_classification_relationship(
    regulatory_patches
):

    return (
        regulatory_patches.assign(
            licence=regulatory_patches['licence']
            .astype('string')
            .fillna(UNKNOWN_LABEL)
        )
        .groupby(['licence', 'Classification_Status'])
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum')
        )
        .reset_index()
    )


def evaluate_classification_agreement(regulatory_patches):

    comparable_patches = regulatory_patches.loc[
        regulatory_patches['Likely_Galamsey'].notna()
        & regulatory_patches['Water_Regulatory_Overlap'].notna()
    ]

    agreement_count = (
        comparable_patches['Likely_Galamsey']
        .eq(comparable_patches['Water_Regulatory_Overlap'])
        .sum()
    )

    return {
        'Comparable_Patches': len(comparable_patches),
        'Agreement_Count': int(agreement_count),
        'Disagreement_Count': (
            len(comparable_patches) - int(agreement_count)
        ),
        'Agreement_Pct': (
            agreement_count / len(comparable_patches) * 100
            if len(comparable_patches) else None
        )
    }
