from opengaffer_client.demo_data import WORLD, build_world


def test_world_is_deterministic() -> None:
    assert build_world() == WORLD


def test_world_shape() -> None:
    assert len(WORLD.clubs) == 18
    assert all(len(club.players) == 20 for club in WORLD.clubs)
    assert WORLD.player_count == 360
    assert len(WORLD.standings) == 18
    assert WORLD.matchweeks == 17
    assert WORLD.match_count == 153


def test_standings_are_consistent() -> None:
    assert [row.position for row in WORLD.standings] == list(range(1, 19))
    for row in WORLD.standings:
        assert row.played == row.won + row.drawn + row.lost == WORLD.matchweeks
        assert row.points == row.won * 3 + row.drawn
        assert row.goal_difference == row.goals_for - row.goals_against

    assert sum(row.goals_for for row in WORLD.standings) == WORLD.total_goals
    assert sum(row.goals_against for row in WORLD.standings) == WORLD.total_goals

    points = [row.points for row in WORLD.standings]
    assert points == sorted(points, reverse=True)


def test_top_scorers_are_sorted() -> None:
    assert WORLD.top_scorers
    goals = [scorer.goals for scorer in WORLD.top_scorers]
    assert goals == sorted(goals, reverse=True)
    assert all(scorer.goals > 0 for scorer in WORLD.top_scorers)


def test_transfers_have_fees() -> None:
    assert len(WORLD.transfers) == 16
    assert all(transfer.fee > 0 for transfer in WORLD.transfers)
    fees = [transfer.fee for transfer in WORLD.transfers]
    assert fees == sorted(fees, reverse=True)
    assert all(transfer.from_club != transfer.to_club for transfer in WORLD.transfers)


def test_liguilla_bracket_is_complete() -> None:
    bracket = WORLD.bracket
    assert len(bracket.quarterfinals) == 4
    assert len(bracket.semifinals) == 2
    assert bracket.champion == bracket.final.winner
    assert bracket.champion in {bracket.final.home, bracket.final.away}

    for tie in (*bracket.quarterfinals, *bracket.semifinals, bracket.final):
        assert tie.winner in {tie.home, tie.away}
        assert len(tie.home_legs) == 2
        assert len(tie.away_legs) == 2
        assert tie.home_total >= 0
        assert tie.away_total >= 0
