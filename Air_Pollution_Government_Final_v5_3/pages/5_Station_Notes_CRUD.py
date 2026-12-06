"""MySQL notes CRUD, intentionally no additional login or role system."""
import sys
from pathlib import Path
import pandas as pd
import streamlit as st
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from station_notes_db import connect,init_notes,station_options,read_notes,create_note,update_note,delete_note,CATEGORIES

st.title('Station Research Notes — MySQL CRUD')
st.caption('Create, Read, Update, Delete research notes. Government source records cannot be edited here.')
st.info('Local research/demo functionality. Restrict access before deploying editing features to a public website.')
try:
    con=connect()
    init_notes(con)
except Exception:
    st.error('Cannot connect to MySQL. Check credentials and server status (README_MYSQL.md).')
    st.stop()
try:
    stations=station_options(con)
    if not stations:
        st.warning('No stations yet. Import the government snapshot or run the migration first.')
        st.stop()
    options={int(s['id']):f"{s['name']} — {s['city']}, {s['state']}" for s in stations}
    st.subheader('Create')
    with st.form('new_note',clear_on_submit=True):
        station_id=st.selectbox('Station',list(options),format_func=lambda k:options[k])
        category=st.selectbox('Category',CATEGORIES)
        note=st.text_area('Research note',max_chars=2000)
        created=st.form_submit_button('Create note')
    if created:
        try:
            create_note(con,station_id,category,note)
            st.success('Created research note.')
            st.rerun()
        except ValueError as e:
            st.error(str(e))
        except Exception:
            st.error('Could not save the note. Please check the database connection and input.')

    st.subheader('Read')
    filt=st.selectbox('Filter station',[0]+list(options),format_func=lambda k:'All' if k==0 else options[k])
    notes=read_notes(con,None if filt==0 else filt)
    if notes:
        st.dataframe(pd.DataFrame(notes),hide_index=True,width='stretch')
        by_id={int(n['id']):n for n in notes}
        chosen_id=st.selectbox('Choose note',list(by_id),format_func=lambda k:f"#{k} — {by_id[k]['station']}")
        selected=by_id[chosen_id]
        st.subheader('Update')
        with st.form('change_note'):
            cat=st.selectbox('Category to save',CATEGORIES,index=CATEGORIES.index(selected['category']))
            txt=st.text_area('Updated text',value=selected['note'],max_chars=2000)
            updated=st.form_submit_button('Update note')
        if updated:
            try:
                if update_note(con,chosen_id,cat,txt):
                    st.success('Note updated.')
                    st.rerun()
                st.warning('Selected note no longer exists.')
            except ValueError as e:
                st.error(str(e))
        st.subheader('Delete')
        confirmed=st.checkbox('I confirm deleting this research note')
        if st.button('Delete note',disabled=not confirmed):
            if delete_note(con,chosen_id):
                st.success('Note deleted. Government data was not changed.')
                st.rerun()
    else:
        st.info('No research notes for this selection.')
finally:
    con.close()
