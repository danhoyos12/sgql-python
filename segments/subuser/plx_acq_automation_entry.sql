select 
	c.contact_id, 
	c.updated_at 
from contact_data as c 
join event_data as e on c.contact_id = e.contact_id 
where e.event_source = 'mail' 
and e.event_type = 'delivered' 
and e.DATA:payload.unique_args.mc_auto_id = 'ea0722ec-63fe-4583-8834-e6c8eef1f6f0' 
and e.DATA:payload.unique_args.mc_auto_step_id = '3f25fdcd-a25f-49ca-8101-a46fd736a6d2' 
and e.timestamp >= timestampadd(day, -1, current_timestamp()) 
and c.orders = 1