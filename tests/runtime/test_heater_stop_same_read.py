"""A heater stop must be confirmed by the grid and heater power of one Home Assistant read.

2026-11-29, 22:34: the heater reached 55 °C and its thermostat cut the power 30 s before SEM sent
« Objectif atteint ». The Ariston cloud read OFF from 22:39, but every Home Assistant read stamped
its 1843 entities one after the other: the grid came 0.2 ms « before » the heater power, so the
stop frame was refused and SEM showed « vérification requise » all evening.
"""
import itertools
from datetime import timedelta

import httpx
import pytest

from app.connectors.home_assistant import client
from app.connectors.home_assistant.client import HomeAssistantSource
from app.domain.devices import DeviceState
from app.domain.measurements import utcnow
from app.runtime.dispatcher import Dispatcher
from app.settings import DeviceConfig, HomeAssistantConfig
from app.storage.database import SQLiteStore

TANK = DeviceConfig(id='tank', name='Ballon', kind='water_heater', target=55, min_power_w=2570, max_power_w=2570,
                    armed=True, mode='off_peak_solar')


def ha_read(entities):
    """One /api/states answer, with the grid listed before the heater meter as on the real install."""
    stamp = (utcnow()-timedelta(minutes=20)).isoformat()
    states = [{'entity_id': entity, 'state': value, 'attributes': {'unit_of_measurement': 'W'},
               'last_updated': stamp} for entity, value in entities]
    return httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=states)))


@pytest.fixture(autouse=True)
def ticking_clock(monkeypatch):
    """The Linux clock of the container moves between two calls, unlike a coarse Windows clock."""
    start = utcnow(); calls = itertools.count()
    monkeypatch.setattr(client, 'utcnow', lambda: start+timedelta(microseconds=next(calls)))


async def source():
    filler = [(f'sensor.other_{i}', '1') for i in range(2000)]
    http = ha_read([('sensor.grid', '600')]+filler+[('sensor.chauffe_eau', '0')])
    ha = HomeAssistantSource(HomeAssistantConfig(url='http://ha.test', grid_entity='sensor.grid',
                             device_power_entities={'tank': 'sensor.chauffe_eau'}), 'token', http=http)
    await ha.connect()
    return ha


async def test_one_read_gives_all_its_entities_the_same_time():
    ha = await source()
    snapshot = ha.snapshot()
    assert snapshot.grid.checked_at == ha.device_power('tank').checked_at


async def test_a_native_off_after_a_stop_sent_on_an_idle_heater_is_confirmed(tmp_path):
    ha = await source()
    snapshot = ha.snapshot(); now = snapshot.at
    sent = now-timedelta(minutes=5)
    state = DeviceState('tank', ha.device_power('tank'), 'off', True, measured_at=now-timedelta(seconds=2),
                        temperature=56, target_temperature=55)
    snapshot = snapshot.__class__(**{**snapshot.__dict__, 'device_states': {'tank': state}, 'site_limit_w': 11000})
    dispatcher = Dispatcher(SQLiteStore(tmp_path/'db'))
    dispatcher.records['tank'] = {'id': 'stop', 'status': 'accepted', 'action': 'suspend', 'power_w': 0,
        'sent_at': sent.isoformat(), 'expires_at': (sent+timedelta(seconds=90)).isoformat(),
        'confirm_by': (sent+timedelta(seconds=630)).isoformat(), 'reason': 'Objectif atteint', 'power_before_w': 0}
    assert dispatcher.reconcile(snapshot, {'tank': TANK}) == ['tank']
