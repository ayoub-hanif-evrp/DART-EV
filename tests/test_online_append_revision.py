from dart_ev.realism.online import OnlineGraph
from dart_ev.incremental import Grid, Index, Arc, Batch

def test_online_index_append_syncs_revision_before_apply():
    g = OnlineGraph(
        Grid(0, 4, 1, 10, 1),
        [('o', 0), ('a', 1), ('t', 3)],
        [Arc(0, 0, 1, (1,)), Arc(1, 1, 2, (1,))],
        [(2, 0)],
    )
    idx = Index(g, 1)
    g.append_isolates([('b', 2)])
    idx.rows.extend([{}])
    idx._revision = g.revision
    idx.apply(Batch(upsert=(Arc(2, 1, 3, (1,)), Arc(3, 3, 2, (1,))), delete=(), terminals=()))
    assert len(idx.rows) == 4
