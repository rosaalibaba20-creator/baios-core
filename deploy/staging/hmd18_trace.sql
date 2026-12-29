-- Only for the isolated HMD rehearsal tenant: one enrollment, purchase and visit.
-- Use psql -X -qAt -v ON_ERROR_STOP=1. Compare both non-INVALID outputs.
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL DateStyle = 'ISO, YMD';
WITH expected(request_id, event_type, action, payload) AS (
    VALUES
    (:'enroll_request'::uuid, 'ClubMemberEnrolled', 'member.enroll:allowed',
        jsonb_build_object('member_id', :'member_id'::uuid)),
    (:'purchase_request'::uuid, 'ClubActivityRecorded', 'activity.record:allowed',
        jsonb_build_object('member_id', :'member_id'::uuid,
                           'activity_id', :'purchase_id'::uuid, 'kind', 'purchase')),
    (:'visit_request'::uuid, 'ClubActivityRecorded', 'activity.record:allowed',
        jsonb_build_object('member_id', :'member_id'::uuid,
                           'activity_id', :'visit_id'::uuid, 'kind', 'visit'))
)
SELECT CASE WHEN count(*) = 3 AND count(DISTINCT o.request_id) = 3
    AND count(DISTINCT o.message_id) = 3
    AND :'purchase_id'::uuid <> :'visit_id'::uuid
    AND count(*) FILTER (WHERE
        o.resource_id = :'member_id'::uuid AND a.actor_id = :'seller_id'::uuid
        AND a.action = e.action AND o.event_type = e.event_type
        AND o.payload = e.payload AND o.created_at IS NOT NULL
        AND a.recorded_at IS NOT NULL) = 3
    THEN json_agg(json_build_array(o.request_id, o.message_id, o.created_at, a.recorded_at)
                  ORDER BY o.request_id)::text
    ELSE 'INVALID' END
FROM public.baios_tenant_outbox o
LEFT JOIN public.baios_tenant_audit a USING (tenant_id, request_id)
LEFT JOIN expected e ON e.request_id = o.request_id
WHERE o.tenant_id = :'tenant_id'::uuid;
COMMIT;
