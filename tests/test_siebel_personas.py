"""Unit tests for Options 3/4/5 persona mapping (no Siebel network required)."""
from motabhai.siebel_personas import (
    SERVICE_TO_LOGIN,
    get_persona,
    greeting_for_service,
    resolve_login_from_text,
)


def test_option_logins():
    assert SERVICE_TO_LOGIN["siebel_sales"] == "TRAINEE10"
    assert SERVICE_TO_LOGIN["vodacom_care_agent"] == "TRAINEE11"
    assert SERVICE_TO_LOGIN["vodacom_customer_self_service"] == "TRAINEE12"


def test_resolve_named_personas():
    assert resolve_login_from_text("Act as Vodacomm Employee SalesRep Ronny") == "TRAINEE10"
    assert resolve_login_from_text("Act as Vodacomm Employee Customer Care Rep John") == "TRAINEE11"
    assert resolve_login_from_text("Act as Vodacomm Customer") == "TRAINEE12"
    assert resolve_login_from_text("connect as trainee11") == "TRAINEE11"


def test_display_and_greeting():
    assert "Ronny" in get_persona("TRAINEE10")["role_title"]
    assert "John" in get_persona("TRAINEE11")["role_title"]
    assert "Customer" in get_persona("TRAINEE12")["role_title"]
    assert "Ronny" in greeting_for_service("siebel_sales")
    assert "John" in greeting_for_service("vodacom_care_agent")
    assert "Customer" in greeting_for_service("vodacom_customer_self_service")
