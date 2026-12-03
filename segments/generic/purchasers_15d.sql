SELECT 
	c.contact_id, 
	c.updated_at 
FROM contact_data c
WHERE c.LastOrderDate > TIMESTAMPADD(DAY, -15, CURRENT_TIMESTAMP()) 
	-- this criteria excludes people who are still in the welcome series
	AND c.created_at < timestampadd(DAY, -13, current_timestamp()) 
	AND c.seedlist IS NULL
