import streamlit as st
import pandas as pd
import smartsheet


@st.cache_data(ttl=300)
def smartsheet_to_dataframe(sheet_id):
    smartsheet_client = smartsheet.Smartsheet(st.secrets['smartsheet']['access_token'])
    sheet             = smartsheet_client.Sheets.get_sheet(sheet_id)
    columns           = [col.title for col in sheet.columns]
    rows              = []
    for row in sheet.rows: rows.append([cell.value for cell in row.cells])
    return pd.DataFrame(rows, columns=columns)


APP_NAME = 'Task Tally'

st.set_page_config(page_title=APP_NAME, page_icon='🧮', layout='wide')

st.image(st.secrets['images']["rr_logo"], width=100)

st.title(APP_NAME)
st.info('Counts of tasks per property with flagging of priority properties.')

file = st.file_uploader('breezeway-task-custom-export', type=['csv'])

if file:

    df                          = pd.read_csv(file)
    df['Total cost']            = df['Total cost'].fillna(0)
    df["Unit_Code"]             = df["Property"].str.extract(r'\(([^)]+)\)')
    df['Tasks']                 = 1

    total_summary               = df.groupby('Property')['Tasks'].sum().reset_index()
    zero_summary                = df[df['Total cost'] == 0].groupby('Property')['Tasks'].sum().reset_index()

    summary                     = total_summary.merge(zero_summary, on='Property', how='left', suffixes=('_total', '_zero'))
    summary['Tasks_zero']       = summary['Tasks_zero'].fillna(0).astype(int)
    
    summary["Unit_Code"]        = summary["Property"].str.extract(r'\(([^)]+)\)')

    df                          = smartsheet_to_dataframe(st.secrets['smartsheet']['sheets']['liaisons'])
    df                          = df[['Unit_Code', 'OL', 'HL']]

    final                       = summary.merge(df, on='Unit_Code', how='left')
    final                       = final[['Unit_Code', 'Property', 'Tasks_total', 'Tasks_zero', 'OL', 'HL']]
    final.columns               = ['Unit_Code', 'Property', 'Tasks', '$0 Tasks', 'OL', 'HL']

    final['Less than 5']        = final['Tasks'] < 5
    final['Less than 3 zero']   = final['$0 Tasks'] < 3

    def build_flag(row):
        if row['Less than 5'] and row['Less than 3 zero']:  return 'LOW_TASKS + LOW_ZEROS'
        elif row['Less than 5'] or row['Less than 3 zero']: return 'LOW_TASKS' if row['Less than 5'] else 'LOW_ZEROS'
        else:                                               return None
    
    final['Flag']               = final.apply(build_flag, axis=1)
    final                       = final.drop(columns=['Less than 5', 'Less than 3 zero'])
    final                       = final.sort_values(by=['HL','Flag','OL']).reset_index(drop=True)

    st.dataframe(final, width='stretch', hide_index=True)

    st.download_button('Download', data=final.to_csv(index=False).encode('utf-8'), file_name='task_tally.csv', mime='text/csv', type='primary', use_container_width=True)
