from io import BytesIO
import pandas as pd

def make_xls(data: pd.DataFrame) -> bytes:
    import xlwt
    wb = xlwt.Workbook()
    ws = wb.add_sheet("JourneySpend Prospects")
    for c, name in enumerate(data.columns):
        ws.write(0, c, str(name))
    for r, row in enumerate(data.itertuples(index=False, name=None), start=1):
        for c, value in enumerate(row):
            if pd.isna(value):
                value = ""
            elif hasattr(value, "item"):
                value = value.item()
            ws.write(r, c, value)
    output = BytesIO()
    wb.save(output)
    return output.getvalue()
