-- provider_view took the alphabetical minimum of the usual names, or of all
-- names when there was no usual one, so a former name (use old or maiden, or
-- an end_date in the past) could be chosen over the current name. Pick one
-- name per individual in the same order as the Practitioner API
-- (RELATED_NAMES_SQL in backend/fastapi_app/practitioner_native_service.py):
-- names still in use first, then by use, then the most recent start_date.
-- A former name is used only when the individual has no other name.
--
-- A materialized view's query cannot be altered, so provider_view is
-- recreated. provider_to_location_view (V18.6) reads it and is recreated
-- unchanged.

drop materialized view if exists npd.provider_to_location_view;
drop materialized view if exists npd.provider_view;

create materialized view npd.provider_view as
select p.individual_id, p.npi, n.first_name, n.last_name
from npd.provider p
left join (
    select distinct on (individual_id) individual_id, first_name, last_name
    from npd.individual_to_name
    order by individual_id,
             (name_use_id in (6, 7) or coalesce(end_date < current_date, false)),
             name_use_id,
             start_date desc nulls last,
             last_name, first_name, middle_name
) n on p.individual_id = n.individual_id;

create index on npd.provider_view(last_name, first_name);

create materialized view npd.provider_to_location_view as select
pl.location_id,
pl.other_address_id,
pl.nucc_code,
pl.specialty_id,
pl.id,
pl.provider_role_code,
pl.other_phone_id,
pl.other_endpoint_id,
pl.active,
pl.provider_to_organization_id,
l.name as location_name,
p.first_name as practitioner_first_name,
p.last_name as practitioner_last_name,
o.name as organization_name
from npd.provider_to_location pl
left join npd.provider_to_organization po on po.id = pl.provider_to_organization_id
left join npd.provider_view p on p.individual_id = po.individual_id
left join npd.organization_view o on o.id = po.organization_id
left join npd.location l on l.id = pl.location_id;

create index on npd.provider_to_location_view(practitioner_last_name, practitioner_first_name);
create index on npd.provider_to_location_view(organization_name);
create index on npd.provider_to_location_view(location_name);
