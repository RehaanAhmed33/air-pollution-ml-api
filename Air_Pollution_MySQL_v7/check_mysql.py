"""Check MySQL connectivity, schema and migrated data without printing secrets."""
from mysql_store import connect, initialize, count_table

def main():
    try:
        con=connect()
        try:
            initialize(con)
            print('MySQL connection: OK')
            print('Database tables:')
            for table in ('snapshots','stations','readings','research_notes'):
                print(f'  {table}: {count_table(con,table):,} rows')
        finally:
            con.close()
    except Exception as e:
        # Do not reveal driver connection strings which can include secrets.
        print('MySQL connection or initialization failed.')
        print('Check that MySQL Server is started; database exists; environment variables are correct; driver installed.')
        print('Error type:',type(e).__name__)
        raise SystemExit(1)

if __name__=='__main__':main()
