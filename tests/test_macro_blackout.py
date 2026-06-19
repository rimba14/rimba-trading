import sys
from unittest import mock
import time
import json
from pathlib import Path

import MetaTrader5 as mt5
mock_mt5 = mt5

# Mock agents.risk_agent
import agents.risk_agent
mock_risk_agent = agents.risk_agent

import fastapi_sniper

def test_is_in_metals_macro_blackout_non_metal():
    assert fastapi_sniper.is_in_metals_macro_blackout("EURUSD") == False

def test_is_in_metals_macro_blackout_active():
    now = time.time()
    mock_events = {
        "upcoming_events": [
            {
                "time": now + 300, # 5 mins from now
                "impact": "HIGH",
                "currency": "USD",
                "event": "FOMC"
            }
        ]
    }

    with mock.patch("fastapi_sniper.Path.exists", return_value=True), \
         mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(mock_events))), \
         mock.patch("fastapi_sniper.time.time", return_value=now):
        assert fastapi_sniper.is_in_metals_macro_blackout("XAUUSD") == True

def test_is_in_metals_macro_blackout_inactive():
    now = time.time()
    mock_events = {
        "upcoming_events": [
            {
                "time": now + 3600, # 1 hour from now
                "impact": "HIGH",
                "currency": "USD",
                "event": "FOMC"
            }
        ]
    }

    with mock.patch("fastapi_sniper.Path.exists", return_value=True), \
         mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(mock_events))), \
         mock.patch("fastapi_sniper.time.time", return_value=now):
        assert fastapi_sniper.is_in_metals_macro_blackout("XAUUSD") == False

def test_is_wall5_macro_blackout_active():
    now = time.time()
    # EURUSD is Tier 1, 12h blackout
    mock_events = {
        "upcoming_events": [
            {
                "time": now + 3600 * 5, # 5 hours from now
                "impact": "HIGH",
                "currency": "EUR",
                "event": "ECB"
            }
        ]
    }

    with mock.patch("fastapi_sniper.Path.exists", return_value=True), \
         mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(mock_events))), \
         mock.patch("fastapi_sniper.time.time", return_value=now):
        is_blackout, reason = fastapi_sniper.is_wall5_macro_blackout("EURUSD")
        assert is_blackout == True
        assert "EUR" in reason

def test_is_wall5_macro_blackout_inactive():
    now = time.time()
    # EURUSD is Tier 1, 12h blackout
    mock_events = {
        "upcoming_events": [
            {
                "time": now + 3600 * 15, # 15 hours from now
                "impact": "HIGH",
                "currency": "EUR",
                "event": "ECB"
            }
        ]
    }

    with mock.patch("fastapi_sniper.Path.exists", return_value=True), \
         mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(mock_events))), \
         mock.patch("fastapi_sniper.time.time", return_value=now):
        is_blackout, reason = fastapi_sniper.is_wall5_macro_blackout("EURUSD")
        assert is_blackout == False
