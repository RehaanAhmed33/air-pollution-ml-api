from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "anomaly_review"
EPISODES = REVIEW / "anomaly_episode_review.csv"
SOURCE = REVIEW / "flagged_observations_recalibrated.csv"

st.title("Anomaly Interpretation and Review")
st.caption("Recalibrated historical PM2.5 residual flags • unverified candidate events")
st.warning("An anomaly is a model-data discrepancy, NOT proof of a real-world pollution incident or sensor fault.")
if not EPISODES.exists() or not SOURCE.exists():
    st.error("Missing anomaly review files. Copy the complete anomaly_review folder into the project directory.")
    st.stop()
e = pd.read_csv(EPISODES)
d = pd.read_csv(SOURCE)
if e.empty or d.empty or 'episode_id' not in e or 'episode_id' not in d:
    st.error("Invalid or empty anomaly review data.")
    st.stop()
if int(e['flagged_hours'].sum()) != len(d):
    st.error("Mismatch between episode hours and flagged observation rows. Review inputs.")
    st.stop()

c1,c2,c3,c4=st.columns(4)
c1.metric("Flagged hours",len(d))
c2.metric("Distinct episodes",len(e))
c3.metric("Flagged sites",d['site'].nunique())
c4.metric("With supporting signals",int((e['observations_with_support']>0).sum()))

st.subheader("Scientific status, not verified event types")
labels=e['episode_assessment'].value_counts().rename_axis('assessment').reset_index(name='episodes')
st.dataframe(labels,hide_index=True,width='stretch')
st.bar_chart(labels.set_index('assessment')['episodes'])

st.subheader("Review candidates")
sites=['All']+sorted(e.site.astype(str).unique().tolist())
site=st.selectbox('Location',sites)
assessments=['All']+sorted(e.episode_assessment.astype(str).unique().tolist())
assessment=st.selectbox('Assessment',assessments)
view=e.copy()
if site!='All': view=view.loc[view.site.astype(str)==site]
if assessment!='All': view=view.loc[view.episode_assessment==assessment]
view=view.sort_values('max_absolute_error_ugm3',ascending=False)
st.dataframe(view,hide_index=True,width='stretch')
st.download_button('Download review table',e.to_csv(index=False).encode('utf-8'),file_name='anomaly_episode_review.csv',mime='text/csv')

if not view.empty:
    eid=int(st.selectbox('Inspect episode',view.episode_id.astype(int).tolist()))
    one=e.loc[e.episode_id==eid].iloc[0]
    st.write('**Episode assessment:**',one.episode_assessment)
    st.write('**Evidence limitation:**',one.scientific_status)
    obs=d.loc[d.episode_id==eid].sort_values('target_time')
    relevant=['target_time','site','actual','predicted','absolute_error','direction',
              'pollutant_support','rain_support','regional_support','supporting_evidence']
    st.dataframe(obs[[c for c in relevant if c in obs]],hide_index=True,width='stretch')
    st.info('Manual follow-up: check sensor status, pollutant co-variation, local weather, and independent station evidence before claiming an incident.')

st.subheader("Interpretation for the final report")
st.markdown((REVIEW/'FINAL_ANOMALY_SUMMARY.md').read_text(encoding='utf-8'))
