"""A stop sent while the car itself pauses must be confirmed, not block SEM.

2026-11-28, 13:55: the car was full (SuspendedEV, session open, 0 W) when a phase limit made SEM
send its 0 A profile. The Wallbox accepted it and kept answering SuspendedEV every 16 s, never
SuspendedEVSE: the stop was never confirmed and SEM showed « vérification requise » all evening.
"""
from dataclasses import replace
from datetime import timedelta

import pytest

from app.connectors.ocpp.registry import OcppRegistry
from app.connectors.ocpp.station import Station
from app.domain.measurements import Sample, utcnow
from app.domain.site import SiteSnapshot
from app.runtime.dispatcher import Dispatcher
from app.settings import DeviceConfig, SettingsDocument
from app.storage.database import SQLiteStore

CONFIG = DeviceConfig(id='ev', name='EV', kind='charger', charge_point_id='box', armed=True, mode='planned',
                      capabilities_verified=True, offline_behavior_verified=True)


def paused_car(tmp_path, status='SuspendedEV', sent_s_ago=30, status_s_ago=1):
    """A session still open, the 0 A stop sent `sent_s_ago`, the status answered `status_s_ago`."""
    store = SQLiteStore(tmp_path/'db'); store.save_settings(SettingsDocument(devices=[CONFIG]).model_dump(mode='json'))
    registry = OcppRegistry(store, lambda: [CONFIG], lambda _: None)
    station = Station('box', None, registry); registry.stations['box'] = station
    registry.active[('box', 1)] = {'transaction_id': 7, 'meter_start': 0,
                                   'timestamp': (utcnow()-timedelta(hours=5)).isoformat()}
    station.status(1, 'NoError', status, timestamp=(utcnow()-timedelta(seconds=status_s_ago)).isoformat())
    now = utcnow(); sent = now-timedelta(seconds=sent_s_ago)
    snapshot = SiteSnapshot(now, Sample(400, 'W', 'HA-grid', now, now, checked_at=now),
                            device_states={'ev': registry.state('ev')}, site_limit_w=11000)
    dispatcher = Dispatcher(store)
    dispatcher.records['ev'] = {'id': 'stop', 'status': 'accepted', 'action': 'suspend', 'power_w': 0,
        'sent_at': sent.isoformat(), 'expires_at': (sent+timedelta(seconds=90)).isoformat(),
        'confirm_by': (sent+timedelta(seconds=90)).isoformat(), 'reason': 'Limite de courant sur la phase réseau'}
    return dispatcher, snapshot


def test_the_stop_of_a_car_that_pauses_by_itself_is_confirmed(tmp_path):
    dispatcher, snapshot = paused_car(tmp_path)
    assert snapshot.device_states['ev'].transaction_active is True
    assert dispatcher.reconcile(snapshot, {'ev': CONFIG}) == ['ev']
    assert dispatcher.records['ev']['status'] == 'observed'


def test_a_pause_reported_before_the_stop_does_not_confirm_it(tmp_path):
    dispatcher, snapshot = paused_car(tmp_path, sent_s_ago=5, status_s_ago=20)
    before = snapshot.at-timedelta(seconds=20)
    state = replace(snapshot.device_states['ev'], status_measured_at=before, status_received_at=before)
    assert dispatcher.reconcile(replace(snapshot, device_states={'ev': state}), {'ev': CONFIG}) == []


@pytest.mark.parametrize('status', ['Charging', 'Finishing'])
def test_other_states_of_an_open_session_still_do_not_confirm_the_stop(tmp_path, status):
    dispatcher, snapshot = paused_car(tmp_path, status=status)
    assert dispatcher.reconcile(snapshot, {'ev': CONFIG}) == []


def test_a_paused_car_drawing_power_does_not_confirm_the_stop(tmp_path):
    dispatcher, snapshot = paused_car(tmp_path)
    state = snapshot.device_states['ev']; now = snapshot.at
    state = replace(state, observed_power=Sample(1400, 'W', 'OCPP MeterValues', now, now, checked_at=now))
    assert dispatcher.reconcile(replace(snapshot, device_states={'ev': state}), {'ev': CONFIG}) == []


@pytest.mark.asyncio
async def test_the_evening_block_clears_itself(tmp_path):
    """The stop of 13:55, still unconfirmed hours later: the next fresh status lifts the block."""
    from app.runtime.coordinator import Coordinator
    dispatcher, snapshot = paused_car(tmp_path, sent_s_ago=6*3600)
    dispatcher.store.set('runtime_commands', dispatcher.records)
    class Adapter:
        async def execute(self, _): raise AssertionError('No physical command is needed')
        async def request_status(self): return True
    runtime = Coordinator(dispatcher.store, adapters={'ev': Adapter()})
    runtime.errors['ev'] = 'Résultat de commande inconnu : vérification requise'
    runtime.engine.requested['ev'] = 0
    await runtime.tick(snapshot)
    assert runtime.dispatcher.records['ev']['status'] == 'observed'
    assert 'ev' not in runtime.errors
    assert not runtime.reasons['ev'].startswith('Vérification requise')
