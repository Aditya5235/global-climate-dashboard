from dash import Dash, html, dcc
import dash


app = Dash(
    __name__,
    use_pages=True,
    pages_folder="visuals/Pages",
    assets_folder="visuals/static",
    suppress_callback_exceptions=True
)

server = app.server

app.layout = html.Div(
    [
        dcc.Location(id="url"),

        dash.page_container
    ]
)


if __name__ == "__main__":
    app.run(debug=False)