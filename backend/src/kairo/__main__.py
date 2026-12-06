"""`python -m kairo` starts the API with uvicorn."""

import uvicorn


def main() -> None:
    uvicorn.run("kairo.api.app:app_factory", factory=True, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
