from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_answers_and_refuses():
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception and len(app.dataframe[0].value) == 5
    app.text_input[0].set_value("total revenue").run()
    assert not app.exception and app.metric[0].value.startswith("₹")
    app.text_input[0].set_value("what is the weather").run()
    assert not app.exception and app.warning
