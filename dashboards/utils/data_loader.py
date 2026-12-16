
import os
import json
from pathlib import Path

import pandas as pd
import numpy as np
import geopandas as gpd
import streamlit as st


DASHBOARD_DIR = Path(__file__).resolve().parents[1]

PROJECT_DIR = Path(
    os.environ.get('GIERS_PROJECT_DIR', str(DASHBOARD_DIR.parent))
).resolve()

REGISTRY_PATH = DASHBOARD_DIR / 'assets' / 'data_registry.json'

DATA_REGISTRY = json.loads(
    REGISTRY_PATH.read_text(encoding='utf-8')
)


STRING_COLUMNS = [

    'id',
    'district',
    'licence',
    'near',
    'likely_galamsey',
    'associated_rivers',
    'shapeID',
    'Region_ID',
    'Region_Name',
    'National_ID',
    'National_Name',
    'District_Boundary_ID',
    'District_Boundary_Name'

]


BOOLEAN_COLUMNS = [

    'river_associated',
    'within_1km_settlement',
    'no_licence_or_prospecting',
    'large_area_flag',
    'classification_available',
    'water_information_available',
    'district_available',
    'settlement_information_available',
    'regulatory_river_overlap',
    'large_river_associated_patch',
    'regulatory_community_overlap',
    'Priority_Area',
    'Risk_Category_Stable',
    'Has_Targeted_Action',
    'settled',
    'Passed'

] + [f'INT{number:02d}' for number in range(1, 10)]


def resolve_dataset_path(dataset_name):

    if dataset_name not in DATA_REGISTRY:

        raise KeyError(
            f'Unregistered GIERS dataset: {dataset_name}'
        )

    dataset_path = PROJECT_DIR / DATA_REGISTRY[dataset_name]

    if not dataset_path.is_file():

        raise FileNotFoundError(
            f'GIERS dataset unavailable: {dataset_path}'
        )

    return dataset_path


@st.cache_data(show_spinner=False)
def read_csv_dataset(dataset_path, file_version):

    available_columns = pd.read_csv(
        dataset_path, nrows=0
    ).columns

    dataset_types = {

        column: 'string'

        for column in STRING_COLUMNS

        if column in available_columns

    }

    dataset_types.update({

        column: 'boolean'

        for column in BOOLEAN_COLUMNS

        if column in available_columns

    })

    return pd.read_csv(

        dataset_path,

        dtype=dataset_types,

        low_memory=False

    )


def load_csv(dataset_name):

    dataset_path = resolve_dataset_path(dataset_name)

    return read_csv_dataset(

        str(dataset_path),

        dataset_path.stat().st_mtime_ns

    )


@st.cache_data(show_spinner=False)
def read_spatial_dataset(dataset_path, file_version):

    spatial_dataset = gpd.read_file(dataset_path)

    if spatial_dataset.crs is None:

        raise ValueError(
            f'Missing spatial CRS: {dataset_path}'
        )

    return spatial_dataset.to_crs('EPSG:4326')


def load_spatial(dataset_name):

    dataset_path = resolve_dataset_path(dataset_name)

    return read_spatial_dataset(

        str(dataset_path),

        dataset_path.stat().st_mtime_ns

    )


def load_patch_data():

    patch_data = load_csv(
        'Patch Intervention Recommendations'
    )

    boundary_membership = load_csv(
        'Patch Administrative Membership'
    )

    if not patch_data['id'].is_unique:

        raise ValueError('Duplicate analytical patch identifiers')

    if not boundary_membership['id'].is_unique:

        raise ValueError('Duplicate spatial patch identifiers')

    if set(patch_data['id']) != set(boundary_membership['id']):

        raise ValueError('Analytical and spatial identifiers differ')

    analytical_reference = (
        patch_data.set_index('id').sort_index()
    )

    spatial_reference = (
        boundary_membership.set_index('id').sort_index()
    )

    pd.testing.assert_series_equal(

        analytical_reference['district'],

        spatial_reference['district']

    )

    if not np.allclose(

        analytical_reference[['ha', 'lat', 'lon']],

        spatial_reference[['ha', 'lat', 'lon']],

        rtol=0,

        atol=1e-8

    ):

        raise ValueError('Original patch measurements differ')

    additional_boundary_columns = [

        column

        for column in boundary_membership.columns

        if column not in patch_data.columns

    ]

    integrated_patch_data = patch_data.merge(

        boundary_membership[
            ['id'] + additional_boundary_columns
        ],

        on='id',

        how='left',

        validate='one_to_one'

    )

    if len(integrated_patch_data) != len(patch_data):

        raise ValueError('Patch population changed during integration')

    for date_column in [

        'first_seen',

        'last_seen',

        'data_up_to'

    ]:

        integrated_patch_data[date_column] = pd.to_datetime(

            integrated_patch_data[date_column],

            errors='raise'

        )

    return apply_validated_administration(integrated_patch_data)


def load_monthly_trends():

    monthly_trends = load_csv(
        'Monthly Disturbance Trends'
    )

    monthly_trends['month'] = pd.to_datetime(

        monthly_trends['month'],

        errors='raise'

    )

    return monthly_trends.sort_values(
        'month'
    ).reset_index(drop=True)


def dataframe_to_csv(analytical_data):

    return analytical_data.to_csv(
        index=False
    ).encode('utf-8-sig')


def apply_validated_administration(analytical_data):

    administrative_reference = load_csv(
        'Validated Patch Administration'
    )

    administrative_reference = (
        administrative_reference[
            [
                'id',
                'district',
                'Validated_District',
                'Validated_Region',
                'Administrative_Number',
                'Administrative_Match_Status',
                'Regional_Agreement'
            ]
        ]
        .rename(columns={'district': 'Source_District'})
        .copy()
    )

    administrative_reference['id'] = (
        administrative_reference['id'].astype('string')
    )

    if not administrative_reference['id'].is_unique:

        raise ValueError(
            'Duplicate validated administrative identifiers'
        )

    standardized_data = analytical_data.copy()

    standardized_data['id'] = (
        standardized_data['id'].astype('string')
    )

    if not set(standardized_data['id']).issubset(
        set(administrative_reference['id'])
    ):

        raise ValueError(
            'Validated administrative assignments are incomplete'
        )

    overlapping_columns = (
        set(standardized_data.columns)
        & set(administrative_reference.columns)
    ) - {'id'}

    if overlapping_columns:

        raise ValueError(
            f'Existing administrative columns: {overlapping_columns}'
        )

    standardized_data = standardized_data.merge(
        administrative_reference,
        on='id',
        how='left',
        validate='many_to_one',
        sort=False
    )

    pd.testing.assert_series_equal(
        standardized_data['district'].astype('string'),
        standardized_data['Source_District'].astype('string'),
        check_names=False
    )

    if len(standardized_data) != len(analytical_data):

        raise ValueError(
            'Analytical population changed during standardization'
        )

    for administrative_column in [
        'Source_District',
        'Validated_District',
        'Validated_Region',
        'Administrative_Match_Status',
        'Regional_Agreement'
    ]:

        standardized_data[administrative_column] = (
            standardized_data[administrative_column]
            .astype('string')
        )

    standardized_data['district'] = (
        standardized_data['Validated_District']
    )

    return standardized_data

