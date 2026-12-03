SELECT c.contact_id, c.updated_at
FROM contact_data c
WHERE c.LastOrderDate > TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP())
  AND c.created_at < TIMESTAMPADD(DAY, -13, CURRENT_TIMESTAMP())
  AND c.seedlist IS NULL