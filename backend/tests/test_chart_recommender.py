"""Tests for chart recommendation logic."""

from app.services.chart_recommender import recommend_chart, build_chart_config


class TestRecommendChart:
    def test_single_number(self) -> None:
        result = recommend_chart("number", ["total"], [[42]], 1)
        assert result == "number"

    def test_string_and_number_is_bar(self) -> None:
        result = recommend_chart("bar", ["name", "count"], [["a", 10], ["b", 20]], 2)
        assert result == "bar"

    def test_ordinal_and_number_is_line(self) -> None:
        rows = [[h, h * 100] for h in range(24)]
        result = recommend_chart("line", ["hour", "count"], rows, 24)
        assert result == "line"

    def test_many_columns_is_table(self) -> None:
        result = recommend_chart("bar", ["a", "b", "c", "d"], [[1, 2, 3, 4]], 1)
        assert result == "table"

    def test_empty_data_is_table(self) -> None:
        result = recommend_chart("bar", [], [], 0)
        assert result == "table"

    def test_llm_pie_suggestion_with_few_rows(self) -> None:
        rows = [["a", 30], ["b", 40], ["c", 30]]
        result = recommend_chart("pie", ["name", "value"], rows, 3)
        assert result == "pie"

    def test_override_when_shape_mismatch(self) -> None:
        # LLM says line but data is string+number → should be bar
        result = recommend_chart("line", ["dept", "count"], [["frozen", 10], ["bakery", 20]], 2)
        assert result == "bar"

    def test_single_row_single_col(self) -> None:
        result = recommend_chart("table", ["count"], [[100]], 1)
        assert result == "number"


class TestBuildChartConfig:
    def test_number_config(self) -> None:
        config = build_chart_config("number", ["total"], [[3421083]], None)
        assert config["chart_type"] == "number"
        assert config["value"] == 3421083

    def test_bar_config(self) -> None:
        config = build_chart_config(
            "bar", ["dept", "count"], [["a", 10]], {"title": "Test", "x_column": "dept", "y_column": "count"}
        )
        assert config["x_column"] == "dept"
        assert config["y_column"] == "count"

    def test_table_config(self) -> None:
        config = build_chart_config("table", ["a", "b"], [[1, 2]], None)
        assert config["chart_type"] == "table"
