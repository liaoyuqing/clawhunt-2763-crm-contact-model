"""Model package: importing it registers every table on ``Base.metadata``."""

from crm.models.base import Base, PublicFieldsMixin
from crm.models.company import CrmCompany
from crm.models.contact import CrmContact

__all__ = ["Base", "PublicFieldsMixin", "CrmCompany", "CrmContact"]
