"""MotaBhai phone-first assistant service with Siebel CRM integration."""

from motabhai.siebel import SiebelClient, SiebelConfig, SiebelRestError, explain_siebel_error

__all__ = ["SiebelClient", "SiebelConfig", "SiebelRestError", "explain_siebel_error"]
