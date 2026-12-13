from mcp.server.fastmcp import FastMCP

from . import files

server = FastMCP("Echo documents")


@server.tool()
def inspect_file(name: str, digest: str, day: str) -> dict:
    """Read one matching snapshot and return evidence. No write or launch tools."""
    try:
        raw, actual = files.read(name)
        if actual != digest:
            return {"error": "Plik zmienił się. Przygotuj nowy plan."}
        if name.lower().endswith(".pdf"):
            return {"pages": files.pdf(raw)}
        if name.lower().endswith(".xlsx"):
            return {"text": files.sheet(raw)}
        return {"text": files.report(raw, day)}
    except Exception:
        return {
            "error": "Nie można odczytać danych. Sprawdź format, nagłówki, duplikaty i limity. PDF wymaga warstwy tekstowej."
        }


if __name__ == "__main__":
    server.run(transport="stdio")
