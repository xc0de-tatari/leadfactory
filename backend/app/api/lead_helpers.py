from app.core.lead_channels import channel_for_source
from app.models.lead import Lead
from app.schemas.lead import LeadResponse


def lead_to_response(lead: Lead) -> LeadResponse:
    return LeadResponse.model_validate(lead).model_copy(
        update={"lead_channel": channel_for_source(lead.source).value}
    )
