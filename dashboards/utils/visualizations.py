
import pandas as pd
import plotly.graph_objects as go

from utils.ui_components import COLOURS, UNKNOWN_LABEL


def apply_chart_theme(figure, height=400):

    figure.update_layout(
        template='plotly_white',
        height=height,
        font=dict(
            family='Arial',
            size=12,
            color=COLOURS['slate']
        ),
        margin=dict(l=15, r=20, t=45, b=30),
        hoverlabel=dict(bgcolor='white'),
        legend=dict(
            orientation='h',
            y=1.12,
            x=0
        )
    )

    return figure


def summarize_disturbance(patch_data, grouping_column):

    disturbance_summary = (
        patch_data.assign(
            Analytical_Group=patch_data[grouping_column]
            .astype('string')
            .fillna(UNKNOWN_LABEL)
        )
        .groupby('Analytical_Group')
        .agg(
            Patches=('id', 'size'),
            Total_Area_ha=('ha', 'sum')
        )
        .reset_index()
        .rename(columns={
            'Analytical_Group': grouping_column
        })
    )

    total_patches = len(patch_data)
    total_area = patch_data['ha'].sum()

    disturbance_summary['Patch_Share_Pct'] = (
        disturbance_summary['Patches'] / total_patches * 100
        if total_patches else 0
    )

    disturbance_summary['Area_Share_Pct'] = (
        disturbance_summary['Total_Area_ha'] / total_area * 100
        if total_area > 0 else 0
    )

    return disturbance_summary.sort_values(
        'Total_Area_ha',
        ascending=False
    ).reset_index(drop=True)


def disturbance_ranking_chart(
    disturbance_summary,
    grouping_column,
    chart_title,
    maximum_groups=None
):

    chart_data = disturbance_summary.copy()

    if maximum_groups is not None:
        chart_data = chart_data.head(maximum_groups)

    chart_data = chart_data.sort_values('Total_Area_ha')

    figure = go.Figure(
        go.Bar(
            x=chart_data['Total_Area_ha'],
            y=chart_data[grouping_column],
            orientation='h',
            marker_color=[
                COLOURS['unknown']
                if group == UNKNOWN_LABEL
                else COLOURS['teal']
                for group in chart_data[grouping_column]
            ],
            customdata=chart_data[
                ['Patches', 'Area_Share_Pct']
            ].to_numpy(),
            hovertemplate=(
                '<b>%{y}</b><br>'
                'Disturbed area: %{x:,.2f} ha<br>'
                'Patches: %{customdata[0]:,.0f}<br>'
                'Selected area share: %{customdata[1]:.2f}%'
                '<extra></extra>'
            )
        )
    )

    figure.update_layout(
        title=chart_title,
        xaxis_title='Disturbed area (ha)',
        yaxis_title=None
    )

    return apply_chart_theme(
        figure,
        height=max(350, len(chart_data) * 32 + 100)
    )


def historical_disturbance_chart(monthly_trends):

    figure = go.Figure()

    historical_indicators = {
        'total_ha': (
            'Total detected disturbance',
            COLOURS['teal']
        ),
        'no_licence_to_mine_ha': (
            'Source-reported no-licence-to-mine area',
            COLOURS['gold']
        )
    }

    for indicator, (label, colour) in historical_indicators.items():

        for settled_status in [True, False]:

            trend_subset = monthly_trends.loc[
                monthly_trends['settled']
                .eq(settled_status)
                .fillna(False)
            ]

            figure.add_trace(
                go.Scatter(
                    x=trend_subset['month'],
                    y=trend_subset[indicator],
                    name=(
                        f'{label} — Settled'
                        if settled_status
                        else f'{label} — Provisional'
                    ),
                    mode='lines+markers',
                    line=dict(
                        color=colour,
                        width=2.5,
                        dash='solid' if settled_status else 'dash'
                    ),
                    marker=dict(size=5),
                    hovertemplate=(
                        '%{x|%B %Y}<br>'
                        '%{y:,.2f} ha'
                        '<extra></extra>'
                    )
                )
            )

    figure.update_layout(
        title='Historical disturbance monitoring',
        xaxis_title='Reference month',
        yaxis_title='Detected disturbance area (ha)',
        hovermode='x unified'
    )

    figure.update_xaxes(
        rangeslider_visible=True,
        tickformat='%b %Y'
    )

    figure = apply_chart_theme(figure, height=480)

    figure.update_layout(
        margin=dict(l=15, r=20, t=110, b=30),
        legend=dict(y=1.20, x=0)
    )

    # GIERS Historical Chart Layout Refinement
    historical_figure = figure

    historical_figure.update_layout(
        title_text='',
        legend=dict(
            orientation='v',
            x=0,
            y=1.02,
            xanchor='left',
            yanchor='bottom',
            font=dict(size=12)
        ),
        margin=dict(t=135),
        height=max(historical_figure.layout.height or 0, 520)
    )

    return historical_figure


def disturbance_size_chart(size_summary):

    size_order = [
        'Small',
        'Moderate',
        'Large',
        'Very Large',
        'Extensive'
    ]

    figure = go.Figure(
        go.Bar(
            x=size_summary['area_class'],
            y=size_summary['Patches'],
            marker_color=COLOURS['teal'],
            customdata=size_summary[
                ['Total_Area_ha', 'Patch_Share_Pct']
            ].to_numpy(),
            hovertemplate=(
                '<b>%{x}</b><br>'
                'Patches: %{y:,}<br>'
                'Disturbed area: %{customdata[0]:,.2f} ha<br>'
                'Patch share: %{customdata[1]:.2f}%'
                '<extra></extra>'
            )
        )
    )

    figure.update_layout(
        title='Disturbance size distribution',
        xaxis_title='Disturbance size class',
        yaxis_title='Number of patches'
    )

    figure.update_xaxes(
        categoryorder='array',
        categoryarray=size_order
    )

    return apply_chart_theme(figure)



def dynamic_district_ranking_chart(
    district_summary,
    ranking_indicator,
    ranking_direction,
    number_of_districts
):

    ranked_districts = district_summary.sort_values(
        [ranking_indicator, 'district'],
        ascending=[ranking_direction == 'Bottom', True]
    ).head(number_of_districts).copy()

    indicator_labels = {
        'Total_Area_ha': 'Disturbed area (ha)',
        'Patches': 'Number of disturbance patches'
    }

    figure = go.Figure(
        go.Bar(
            x=ranked_districts[ranking_indicator],
            y=ranked_districts['district'],
            orientation='h',
            marker_color=COLOURS['teal'],
            customdata=ranked_districts[
                ['Patches', 'Total_Area_ha', 'Area_Share_Pct']
            ].to_numpy(),
            hovertemplate=(
                '<b>%{y}</b><br>'
                'Patches: %{customdata[0]:,.0f}<br>'
                'Disturbed area: %{customdata[1]:,.2f} ha<br>'
                'Selected area share: %{customdata[2]:.2f}%'
                '<extra></extra>'
            )
        )
    )

    figure.update_layout(
        title=(
            f'{ranking_direction} {len(ranked_districts)} '
            f'districts by {indicator_labels[ranking_indicator].lower()}'
        ),
        xaxis_title=indicator_labels[ranking_indicator],
        yaxis_title=None
    )

    figure.update_yaxes(
        categoryorder='array',
        categoryarray=ranked_districts['district'].iloc[::-1].tolist()
    )

    return apply_chart_theme(
        figure,
        height=max(350, len(ranked_districts) * 32 + 100)
    )



def rank_spatial_units(
    spatial_summary,
    ranking_indicator,
    ranking_direction,
    ranking_quantity
):

    if ranking_direction not in ['Top', 'Bottom']:

        raise ValueError('Unsupported ranking direction')

    ranked_spatial_units = (
        spatial_summary.sort_values(
            [ranking_indicator, 'Spatial_Unit'],
            ascending=[
                ranking_direction == 'Bottom',
                True
            ]
        )
        .head(ranking_quantity)
        .reset_index(drop=True)
    )

    ranked_spatial_units.insert(
        0,
        'Rank',
        range(1, len(ranked_spatial_units) + 1)
    )

    return ranked_spatial_units


def spatial_ranking_chart(
    ranked_spatial_units,
    ranking_indicator,
    indicator_label,
    chart_title
):

    figure = go.Figure(
        go.Bar(
            x=ranked_spatial_units[ranking_indicator],
            y=ranked_spatial_units['Spatial_Unit'],
            orientation='h',
            marker_color=COLOURS['teal'],
            customdata=ranked_spatial_units[
                [
                    'Rank',
                    'Patches',
                    'Total_Area_ha',
                    'Mean_ERI'
                ]
            ].to_numpy(),
            hovertemplate=(
                '<b>%{y}</b><br>'
                'Rank: %{customdata[0]:,.0f}<br>'
                'Patches: %{customdata[1]:,.0f}<br>'
                'Disturbed area: %{customdata[2]:,.2f} ha<br>'
                'Mean ERI: %{customdata[3]:.2f}'
                '<extra></extra>'
            )
        )
    )

    figure.update_layout(
        title=chart_title,
        xaxis_title=indicator_label,
        yaxis_title=None
    )

    figure.update_yaxes(
        categoryorder='array',
        categoryarray=(
            ranked_spatial_units['Spatial_Unit']
            .iloc[::-1]
            .tolist()
        )
    )

    return apply_chart_theme(
        figure,
        height=max(
            350,
            len(ranked_spatial_units) * 30 + 100
        )
    )
