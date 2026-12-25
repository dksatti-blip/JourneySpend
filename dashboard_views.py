import streamlit as st

def render_dashboard(data, view, algorithm_name):
    st.subheader(view)
    st.caption(f"Selected scoring method: {algorithm_name}")
    if data.empty:
        st.warning("No records match the selected filters.")
        return
    if view == "Observed Usage":
        st.metric("Customer records", f"{data['customer_id'].nunique():,}")
        if "transaction_count" in data:
            st.metric("Transactions", f"{int(data['transaction_count'].sum()):,}")
        if "total_spend" in data:
            st.metric("Total source spend", f"{data['total_spend'].sum():,.2f}")
        st.dataframe(data, use_container_width=True, hide_index=True)
    else:
        if "probability" in data:
            data = data.sort_values("probability", ascending=False)
            st.metric("Prospective / scored records", f"{len(data):,}")
            st.dataframe(data.head(500), use_container_width=True, hide_index=True)
        else:
            st.info("The selected paid prediction service must be integrated before target scores can be shown.")
            st.dataframe(data, use_container_width=True, hide_index=True)
