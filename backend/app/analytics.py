"""Validates raw sheet rows and calculates dashboard analytics."""
from datetime import datetime, timedelta
import pandas as pd

CATEGORIES = {"Bus rent", "Diesel", "Toll", "Parking", "Check post", "Driver fee",
              "Tea and snacks", "Bus advance", "Own expense", "Safaris", "Boating",
              "Sight scene entry", "Petrol", "Food", "Accommodation"}
MODES = {"Cash", "UPI", "Card", "Bank Transfer", "Other"}
STATUSES = {"Planned", "Ongoing", "Completed"}


def _date(v):
    """Google returns dates as serial numbers (UNFORMATTED) or text. Returns ISO string or None."""
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).date().isoformat()
    s = str(v).strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _num(v):
    try:
        return float(str(v).replace("₹", "").replace(",", "").strip())
    except ValueError:
        return None


def validate(trips_raw, exp_raw):
    """Returns (trips, expenses, errors). Invalid rows are skipped and reported, never summed."""
    errors, trips, ids = [], [], set()
    for i, r in enumerate(trips_raw, start=5):
        tid = str(r["Trip_ID"]).strip()
        start, end = _date(r["Start_Date"]), _date(r["End_Date"])
        budget, travellers = _num(r["Total_Budget"]), _num(r["Total_Travellers"])
        if not tid:
            errors.append(f"Trips row {i}: Trip_ID is missing"); continue
        if tid in ids:
            errors.append(f"Trips row {i}: duplicate Trip_ID {tid}"); continue
        if not start or not end:
            errors.append(f"Trips row {i} ({tid}): invalid date"); continue
        if budget is None or budget <= 0:
            errors.append(f"Trips row {i} ({tid}): budget must be a positive amount"); continue
        if travellers is None or travellers <= 0:
            errors.append(f"Trips row {i} ({tid}): travellers must be above 0"); continue
        ids.add(tid)
        trips.append({"id": tid, "name": str(r["Trip_Name"]), "destination": str(r["Destination"]),
                      "start": start, "end": end, "travellers": int(travellers),
                      "budget": budget, "status": str(r["Status"]).strip() or "Planned"})

    expenses, seen = [], set()
    for i, r in enumerate(exp_raw, start=5):
        eid = str(r["Expense_ID"]).strip()
        tid = str(r["Trip_ID"]).strip()
        cat = str(r["Category"]).strip()
        amt, d = _num(r["Amount"]), _date(r["Date"])
        if not eid:
            errors.append(f"Expenses row {i}: Expense_ID is empty (is the Date filled in?)"); continue
        if eid in seen:
            errors.append(f"Expenses row {i}: duplicate Expense_ID {eid}"); continue
        seen.add(eid)
        if tid not in ids:
            errors.append(f"Expenses row {i} ({eid}): Trip_ID '{tid}' not found in Trips"); continue
        if cat not in CATEGORIES:
            errors.append(f"Expenses row {i} ({eid}): unknown category '{cat}'"); continue
        if amt is None or amt <= 0:
            errors.append(f"Expenses row {i} ({eid}): amount must be a positive number"); continue
        if not d:
            errors.append(f"Expenses row {i} ({eid}): invalid date"); continue
        mode = str(r["Payment_Mode"]).strip()
        expenses.append({"id": eid, "date": d, "trip_id": tid, "category": cat,
                         "description": str(r["Description"]), "amount": amt,
                         "mode": mode if mode in MODES else "Other"})
    return trips, expenses, errors


def compute(trips, expenses, errors):
    df = pd.DataFrame(expenses, columns=["id", "date", "trip_id", "category", "description", "amount", "mode"])
    df["amount"] = df["amount"].astype(float)
    df["date"] = pd.to_datetime(df["date"])

    spent = df.groupby("trip_id")["amount"].sum() if not df.empty else pd.Series(dtype=float)
    trip_rows = []
    for t in trips:
        s = float(spent.get(t["id"], 0.0))
        b, n = t["budget"], t["travellers"]
        trip_rows.append({**t, "start": t["start"], "end": t["end"],
                          "spent": round(s, 2), "remaining": round(b - s, 2),
                          "utilisation": round(s / b * 100, 1) if b else 0.0,
                          "cost_per_traveller": round(s / n, 2) if n else 0.0,
                          "over_budget": s > b})

    completed = [t for t in trip_rows if t["status"] == "Completed"]
    cats = df.groupby("category")["amount"].sum().sort_values(ascending=False) if not df.empty else pd.Series(dtype=float)
    categories = [{"category": k, "amount": round(float(v), 2)} for k, v in cats.items()]
    months = df.groupby(df["date"].dt.strftime("%Y-%m"))["amount"].sum().sort_index() if not df.empty else pd.Series(dtype=float)
    monthly = [{"month": k, "amount": round(float(v), 2)} for k, v in months.items()]

    kpis = {
        "total_expenditure": round(float(df["amount"].sum()) if not df.empty else 0.0, 2),
        "total_trips": len(trips),
        "avg_cost_completed_trip": round(sum(t["spent"] for t in completed) / len(completed), 2) if completed else 0.0,
        "total_planned_budget": round(sum(t["budget"] for t in trips), 2),
        "remaining_budget": round(sum(t["remaining"] for t in trip_rows), 2),
        "top_category": categories[0] if categories else None,
    }

    insights = []
    if categories:
        insights.append(f"{categories[0]['category']} is your highest spending category at ₹{categories[0]['amount']:,.0f}.")
    for t in trip_rows:
        if t["over_budget"]:
            insights.append(f"{t['name']} exceeded its budget by ₹{-t['remaining']:,.0f}.")
    saved = sum(t["remaining"] for t in completed if t["remaining"] > 0)
    if completed:
        insights.append(f"Actual unused budget on completed trips: ₹{saved:,.0f}.")
    for t in trip_rows:
        if t["status"] != "Completed" and t["spent"] > 0:
            insights.append(f"Estimated: {t['name']} has ₹{t['remaining']:,.0f} left if spending stays as recorded.")
    if not expenses:
        insights.append("Not enough expense data yet to generate insights.")

    return {
        "kpis": kpis,
        "trips": trip_rows,
        "expenses": sorted(expenses, key=lambda e: e["date"], reverse=True),
        "categories": categories,
        "monthly": monthly,
        "insights": insights,
        "validation_errors": errors,
    }
