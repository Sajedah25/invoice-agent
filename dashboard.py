from decimal import Decimal

import altair as alt
import pandas as pd
import requests
import streamlit as st
import os
import shutil
import socket
import threading
import time

import uvicorn

API_URL = "http://localhost:8000"
BLUE = "#2a78d6"
GRID = "#e8e7e3"
STATUS = {
    "approved": ("Approved", "#0ca30c"),
    "flagged": ("Waiting for review", "#fab219"),
    "rejected": ("Rejected", "#d03b3b"),
    "needs_review": ("Needs manual entry", "#ec835a"),
    "pending": ("Pending", "#8a8984"),
}

st.set_page_config(page_title="Invoice Agent", page_icon="🧾", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 2rem;}
[data-testid="stMetric"] {background: #ffffff; border: 1px solid #e6e5e1;
    border-radius: 12px; padding: 14px 18px;}
[data-testid="stMetricLabel"] p {color: #52514e;}
.badge {display: inline-flex; align-items: center; gap: 6px; padding: 3px 12px;
    border-radius: 999px; border: 1px solid #e6e5e1; background: #ffffff; font-size: 0.85rem;}
.dot {width: 8px; height: 8px; border-radius: 50%; display: inline-block;}
.field-label {color: #6b6a66; font-size: 0.8rem; margin: 0;}
.field-value {font-weight: 600; margin: 0 0 10px 0;}
.check {padding: 7px 0; border-bottom: 1px solid #f0efec; font-size: 0.92rem;}
.icon-fail {color: #d03b3b; font-weight: 700; margin-right: 8px;}
.icon-pass {color: #0ca30c; font-weight: 700; margin-right: 8px;}
</style>
""", unsafe_allow_html=True)

@st.cache_resource(show_spinner=False)
def start_backend():
    if not os.path.exists("invoices.db") and os.path.exists("seed/demo_invoices.db"):
        shutil.copy("seed/demo_invoices.db", "invoices.db")

    from src.api import app

    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="warning")
    )
    threading.Thread(target=server.run, daemon=True).start()

    for _ in range(50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", 8000)) == 0:
                return True
        time.sleep(0.2)
    return False


start_backend()

def api_get(path, **params):
    response = requests.get(f"{API_URL}{path}", params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def review(invoice_id, decision, note):
    response = requests.post(
        f"{API_URL}/invoices/{invoice_id}/review",
        json={"decision": decision, "note": note},
        timeout=30,
    )
    response.raise_for_status()
    st.rerun()


def money(value):
    if value is None or value == "" or pd.isna(value):
        return "-"
    return f"{Decimal(str(value)):,.2f}"


def badge(status):
    label, color = STATUS.get(status, (status, "#8a8984"))
    return f'<span class="badge"><span class="dot" style="background:{color}"></span>{label}</span>'


def field(label, value):
    return f'<p class="field-label">{label}</p><p class="field-value">{value}</p>'


with st.sidebar:                                    # <-- START: select from here
    st.header("Upload an invoice")
    uploaded = st.file_uploader("PDF invoice", type=["pdf"])
    if uploaded and st.button("Process invoice", type="primary"):
        with st.spinner("Reading and checking the invoice..."):
            response = requests.post(
                f"{API_URL}/invoices",
                files={"file": (uploaded.name, uploaded.getvalue(), "application/pdf")},
                timeout=300,
            )
        if response.ok:
            result = response.json()
            st.success(f"Invoice #{result['id']} processed: {STATUS[result['status']][0]}")
        else:
            st.error(response.json().get("detail", "Upload failed"))  

try:
    invoices = api_get("/invoices")
except requests.ConnectionError:
    st.error("Can't reach the API. Start it in another terminal with: uvicorn src.api:app --reload")
    st.stop()

df = pd.DataFrame(invoices, columns=[
    "id", "source_file", "read_method", "status", "supplier_name", "invoice_number",
    "issue_date", "vat_amount", "total", "processed_at",
])
df["total_num"] = [float(v) if v else 0.0 for v in df["total"]]
df["vat_num"] = [float(v) if v else 0.0 for v in df["vat_amount"]]
approved = df[df["status"] == "approved"]
flagged = df[df["status"] == "flagged"]

st.title("Invoice Agent")
st.caption("Supplier invoices read and checked by AI, with a human in the loop")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Invoices processed", len(df))
k2.metric("Approved spending (SAR)", money(approved["total_num"].sum()))
k3.metric("VAT to reclaim (SAR)", money(approved["vat_num"].sum()))
k4.metric("Waiting for review", len(flagged))

tab_overview, tab_review, tab_all = st.tabs(
    ["Overview", f"Review queue ({len(flagged)})", "All invoices"]
)

with tab_overview:
    if approved.empty:
        st.info("Charts appear once some invoices are approved.")
    else:
        left, right = st.columns(2)

        by_supplier = (approved.groupby("supplier_name")
                       .agg(total=("total_num", "sum"), invoices=("id", "count"))
                       .reset_index())
        supplier_chart = alt.Chart(by_supplier).mark_bar(
            color=BLUE, cornerRadiusEnd=4, size=18
        ).encode(
            x=alt.X("total:Q", title="SAR", axis=alt.Axis(format=",.0f", gridColor=GRID)),
            y=alt.Y("supplier_name:N", sort="-x", title=None),
            tooltip=[
                alt.Tooltip("supplier_name:N", title="Supplier"),
                alt.Tooltip("total:Q", title="Spending (SAR)", format=",.2f"),
                alt.Tooltip("invoices:Q", title="Invoices"),
            ],
        ).properties(width="container", height=alt.Step(36))
        left.markdown("**Spending by supplier**")
        left.altair_chart(supplier_chart)

        monthly = approved.assign(month=pd.to_datetime(approved["issue_date"]).dt.to_period("M"))
        by_month = monthly.groupby("month").agg(total=("total_num", "sum")).reset_index()
        by_month["month_label"] = by_month["month"].dt.strftime("%b %Y")
        month_chart = alt.Chart(by_month).mark_bar(
            color=BLUE, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=36
        ).encode(
            x=alt.X("month_label:N", sort=list(by_month["month_label"]), title=None,
                    axis=alt.Axis(labelAngle=0)),
            y=alt.Y("total:Q", title="SAR", axis=alt.Axis(format=",.0f", gridColor=GRID)),
            tooltip=[
                alt.Tooltip("month_label:N", title="Month"),
                alt.Tooltip("total:Q", title="Spending (SAR)", format=",.2f"),
            ],
        ).properties(width="container", height=260)
        right.markdown("**Spending by month**")
        right.altair_chart(month_chart)

    st.markdown("**Invoices by status**")
    counts = df["status"].value_counts().reindex(STATUS.keys(), fill_value=0).reset_index()
    counts.columns = ["status", "count"]
    counts["label"] = [STATUS[s][0] for s in counts["status"]]
    status_chart = alt.Chart(counts).mark_bar(cornerRadiusEnd=4, size=18).encode(
        x=alt.X("count:Q", title="Invoices", axis=alt.Axis(tickMinStep=1, gridColor=GRID)),
        y=alt.Y("label:N", sort=[STATUS[s][0] for s in STATUS], title=None),
        color=alt.Color("label:N", legend=None, scale=alt.Scale(
            domain=[v[0] for v in STATUS.values()], range=[v[1] for v in STATUS.values()])),
        tooltip=[alt.Tooltip("label:N", title="Status"), alt.Tooltip("count:Q", title="Invoices")],
    ).properties(width="container", height=alt.Step(32))
    st.altair_chart(status_chart)

with tab_review:
    if flagged.empty:
        st.info("Nothing to review right now.")
    else:
        options = list(flagged["id"])
        labels = {r.id: f"#{r.id}  ·  {r.supplier_name}  ·  {r.invoice_number}  ·  SAR {money(r.total)}"
                  for r in flagged.itertuples()}
        selected = st.selectbox("Invoice to review", options, format_func=lambda i: labels[i])
        detail = api_get(f"/invoices/{selected}")

        col_doc, col_info = st.columns([5, 4], gap="large")
        with col_doc:
            preview = requests.get(f"{API_URL}/invoices/{selected}/preview", timeout=30)
            if preview.ok:
                st.image(preview.content)
            else:
                st.warning("The original invoice file is not available.")

        with col_info:
            st.markdown(badge(detail["status"]), unsafe_allow_html=True)
            st.write("")
            f1, f2 = st.columns(2)
            f1.markdown(field("Supplier", detail["supplier_name"]) +
                        field("Invoice number", detail["invoice_number"]) +
                        field("Issue date", detail["issue_date"]), unsafe_allow_html=True)
            f2.markdown(field("VAT number", detail["supplier_vat_number"]) +
                        field("VAT (SAR)", money(detail["vat_amount"])) +
                        field("Total (SAR)", money(detail["total"])), unsafe_allow_html=True)

            st.markdown("**Checks**")
            rows = []
            for c in sorted(detail["checks"], key=lambda c: c["passed"]):
                icon = '<span class="icon-pass">✓</span>' if c["passed"] else '<span class="icon-fail">✕</span>'
                rows.append(f'<div class="check">{icon}{c["message"]}</div>')
            st.markdown("".join(rows), unsafe_allow_html=True)

            st.write("")
            note = st.text_area("Review note", key=f"note_{selected}",
                                placeholder="Why are you approving or rejecting this invoice?")
            b1, b2 = st.columns(2)
            if b1.button("Approve", key=f"approve_{selected}", type="primary"):
                review(selected, "approved", note)
            if b2.button("Reject", key=f"reject_{selected}"):
                review(selected, "rejected", note)

    not_read = df[df["status"].isin(["pending", "needs_review"])]
    if not not_read.empty:
        st.markdown("**Not read yet**")
        for r in not_read.itertuples():
            st.markdown(f"{badge(r.status)} &nbsp; #{r.id} · {r.source_file}", unsafe_allow_html=True)

with tab_all:
    s1, s2 = st.columns([2, 3])
    search = s1.text_input("Search supplier or invoice number")
    chosen = s2.multiselect("Status", list(STATUS.keys()),
                            format_func=lambda s: STATUS[s][0])
    view = df
    if search:
        mask = (view["supplier_name"].fillna("").str.contains(search, case=False) |
                view["invoice_number"].fillna("").str.contains(search, case=False))
        view = view[mask]
    if chosen:
        view = view[view["status"].isin(chosen)]

    table = pd.DataFrame({
        "ID": view["id"],
        "Status": [STATUS.get(s, (s,))[0] for s in view["status"]],
        "Supplier": view["supplier_name"].fillna("-"),
        "Invoice": view["invoice_number"].fillna("-"),
        "Issue date": view["issue_date"].fillna("-"),
        "Total (SAR)": [money(v) for v in view["total"]],
        "Read by": view["read_method"].fillna("-"),
    })
    st.dataframe(table, hide_index=True)
    st.caption(f"{len(table)} of {len(df)} invoices")
