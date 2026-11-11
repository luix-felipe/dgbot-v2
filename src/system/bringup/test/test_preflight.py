"""Fail-closed graph policy with fake contexts/clocks; never opens DDS sockets."""

from types import SimpleNamespace

import pytest
import rclpy
import rclpy.executors

from dgbot_bringup import profiles


SELF = '_dgbot_bringup_preflight'


class Graph:
    def __init__(self, names=(SELF,), publishers=None, services=()):
        self.names = names
        self.publishers = publishers or {}
        self.services = services

    def get_node_names(self):
        return list(self.names)

    def get_publishers_info_by_topic(self, topic):
        return [SimpleNamespace(node_name=name) for name in self.publishers.get(topic, ())]

    def get_service_names_and_types(self):
        return [(name, ['std_srvs/srv/Trigger']) for name in self.services]


@pytest.mark.parametrize('name', sorted(profiles.CRITICAL_NODES))
def test_each_robot_authority_refuses_by_node_name(name):
    _, _, _, occupied = profiles.graph_snapshot(Graph(names=(SELF, name)))
    assert occupied == {name}


@pytest.mark.parametrize('topic', sorted(profiles.CRITICAL_TOPICS))
def test_command_clock_or_profile_publisher_refuses_even_when_renamed(topic):
    _, topics, _, _ = profiles.graph_snapshot(Graph(publishers={topic: ['renamed']}))
    assert topics == {topic}


def test_diagnostic_endpoint_can_refuse_without_node_list_agreement():
    _, _, _, occupied = profiles.graph_snapshot(Graph(publishers={'/diagnostics': ['plc_monitor']}))
    assert occupied == {'plc_monitor'}


def test_renamed_commissioning_service_still_refuses():
    _, _, services, occupied = profiles.graph_snapshot(Graph(
        names=(SELF, 'renamed_monitor')), commissioning_available=True)
    assert services == {'/hardware/plc/health'} and not occupied


def test_global_service_name_without_a_server_does_not_refuse():
    _, _, services, occupied = profiles.graph_snapshot(Graph(services=('/hardware/plc/health',)))
    assert not (services or occupied)


def test_generic_diagnostics_do_not_become_a_blanket_topic_ban():
    names, topics, services, occupied = profiles.graph_snapshot(Graph(
        names=(SELF, 'inspection'), publishers={'/diagnostics': ['inspection']}))
    assert names == {SELF, 'inspection'}
    assert not (topics or services or occupied)


@pytest.fixture
def observer(monkeypatch):
    state = SimpleNamespace(wall=0.0, spins=0, closed=[], actual_domain=83,
                            graphs=[Graph()], fail_create=False, fail_spin=False, domains=[],
                            server_available=False)

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def bind(self, address):
            assert address == ('127.0.0.1', 0)

    class Context:
        def get_domain_id(self):
            return state.actual_domain

    class Node:
        def create_client(self, service_type, name):
            assert name == '/hardware/plc/health'
            return SimpleNamespace(service_is_ready=lambda: state.server_available)

        def get_name(self):
            return SELF

        def graph(self):
            return state.graphs[min(state.spins, len(state.graphs)-1)]

        def get_node_names(self):
            return self.graph().get_node_names()

        def get_publishers_info_by_topic(self, topic):
            return self.graph().get_publishers_info_by_topic(topic)

        def get_service_names_and_types(self):
            return self.graph().get_service_names_and_types()

        def destroy_node(self):
            state.closed.append('node')

    class Executor:
        def __init__(self, **kwargs):
            pass

        def add_node(self, node):
            pass

        def spin_once(self, timeout_sec):
            assert timeout_sec == 0.05
            if state.fail_spin:
                raise RuntimeError('Discovery failed')
            state.spins += 1
            state.wall += 1.0

        def shutdown(self):
            state.closed.append('executor')

    def create(*args, **kwargs):
        if state.fail_create:
            raise RuntimeError('Node creation failed')
        return Node()

    monkeypatch.setenv('ROS_DOMAIN_ID', '83')
    monkeypatch.setattr(profiles.socket, 'socket', lambda *args: Socket())
    monkeypatch.setattr(profiles.time, 'monotonic', lambda: state.wall)
    monkeypatch.setattr(rclpy.context, 'Context', Context)
    monkeypatch.setattr(rclpy, 'init', lambda **kwargs: state.domains.append(kwargs['domain_id']))
    monkeypatch.setattr(rclpy, 'create_node', create)
    monkeypatch.setattr(rclpy, 'shutdown', lambda **kwargs: state.closed.append('context'))
    monkeypatch.setattr(rclpy.executors, 'SingleThreadedExecutor', Executor)
    return state


def test_critical_observation_is_not_lost_before_final_snapshot(observer, capsys):
    observer.graphs = [Graph(), Graph(names=(SELF, 'plc_monitor')), Graph()]
    with pytest.raises(RuntimeError, match='graph already occupied'):
        profiles.check_graph()
    assert observer.spins == 1  # Refuse immediately, not only at the deadline.
    assert observer.closed == ['executor', 'node', 'context']
    assert '"state": "occupied"' in capsys.readouterr().out


def test_clear_graph_retains_original_three_second_observation(observer, capsys):
    profiles.check_graph()
    assert observer.wall == 3.0 and observer.spins == 3
    assert observer.domains == [83]
    assert observer.closed == ['executor', 'node', 'context']
    assert '"state": "clear"' in capsys.readouterr().out


def test_server_availability_refuses_without_node_name_discovery(observer):
    observer.server_available = True
    with pytest.raises(RuntimeError, match='graph already occupied'):
        profiles.check_graph()
    assert observer.spins == 0
    assert observer.closed == ['executor', 'node', 'context']


def test_missing_own_node_is_unverified_not_an_empty_green_graph(observer, capsys):
    observer.graphs = [Graph(names=())]
    with pytest.raises(RuntimeError, match='discovery unverified'):
        profiles.check_graph()
    assert '"state": "unverified"' in capsys.readouterr().out


def test_wrong_context_domain_refuses_before_creating_node(observer):
    observer.actual_domain = 84
    with pytest.raises(RuntimeError, match='domain differs'):
        profiles.check_graph()
    assert observer.closed == ['context']


@pytest.mark.parametrize('failure,closed', [
    ('fail_create', ['context']), ('fail_spin', ['executor', 'node', 'context']),
])
def test_partial_initialization_and_discovery_failure_release_resources(observer, failure, closed):
    setattr(observer, failure, True)
    with pytest.raises(RuntimeError):
        profiles.check_graph()
    assert observer.closed == closed


def test_socket_denial_refuses_before_creating_ros_context(observer, monkeypatch):
    def denied(*args):
        raise PermissionError('socket fixture denial')

    monkeypatch.setattr(profiles.socket, 'socket', denied)
    with pytest.raises(RuntimeError, match='DDS sockets unavailable'):
        profiles.check_graph()
    assert observer.domains == [] and observer.closed == []
