CREATE VIEW activity_notifications AS
SELECT r.customer_id AS user_id, 'requests' AS section, r.request_id AS record_id,
       'quotation_sent' AS event_type, q.quotation_id AS event_id
FROM order_requests r
JOIN quotations q ON q.request_id = r.request_id
WHERE r.status = 'quoted' AND q.status = 'sent'
  AND q.quotation_id = (SELECT MAX(latest.quotation_id) FROM quotations latest WHERE latest.request_id = r.request_id)
UNION ALL
SELECT p.user_id, 'requests', r.request_id, 'request_received', r.request_id
FROM order_requests r JOIN tailor_profiles p ON p.tailor_id = r.tailor_id
WHERE r.status = 'pending'
UNION ALL
SELECT p.user_id, 'requests', r.request_id, 'revision_requested', q.quotation_id
FROM order_requests r JOIN tailor_profiles p ON p.tailor_id = r.tailor_id
JOIN quotations q ON q.request_id = r.request_id
WHERE r.status = 'quoted' AND q.status = 'revision_requested'
  AND q.quotation_id = (SELECT MAX(latest.quotation_id) FROM quotations latest WHERE latest.request_id = r.request_id)
UNION ALL
SELECT r.customer_id, 'orders', o.order_id, 'order_progress', h.history_id
FROM orders o JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
JOIN order_status_history h ON h.order_id = o.order_id
WHERE h.status <> 'confirmed'
UNION ALL
SELECT r.customer_id, 'orders', o.order_id, 'pickup_dispatched', o.order_id
FROM orders o JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
WHERE o.pickup_dispatched_at IS NOT NULL
UNION ALL
SELECT r.customer_id, 'orders', o.order_id, 'fabric_received', f.fabric_id
FROM orders o JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
JOIN fabric_records f ON f.order_id = o.order_id
WHERE f.received_at IS NOT NULL AND r.pickup_address IS NOT NULL
UNION ALL
SELECT p.user_id, 'orders', o.order_id, 'order_confirmed', o.order_id
FROM orders o JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
JOIN tailor_profiles p ON p.tailor_id = r.tailor_id
WHERE o.status = 'confirmed'
UNION ALL
SELECT r.customer_id, 'feedback', o.order_id, 'feedback_available', o.order_id
FROM orders o JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
LEFT JOIN fit_feedback f ON f.order_id = o.order_id
WHERE o.status = 'delivered' AND f.feedback_id IS NULL
UNION ALL
SELECT p.user_id, 'alterations', a.alteration_id, 'alteration_received', a.alteration_id
FROM alteration_requests a JOIN orders o ON o.order_id = a.order_id
JOIN quotations q ON q.quotation_id = o.quotation_id
JOIN order_requests r ON r.request_id = q.request_id
JOIN tailor_profiles p ON p.tailor_id = r.tailor_id
WHERE a.status = 'open';
