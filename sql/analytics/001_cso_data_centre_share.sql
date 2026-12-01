CREATE OR REPLACE VIEW analytics.v_cso_data_centre_share_by_quarter AS
SELECT
    dc.period_code,
    dc.value_gwh AS data_centre_consumption_gwh,
    total.value_gwh AS total_metered_consumption_gwh,
    100.0 * dc.value_gwh / NULLIF(total.value_gwh, 0) AS data_centre_share_pct,
    dc.source_updated_at
FROM curated.cso_mec02_observation AS dc
JOIN curated.cso_mec02_observation AS total
  ON total.period_code = dc.period_code
WHERE dc.consumption_group_code = '10'
  AND total.consumption_group_code = '-';
