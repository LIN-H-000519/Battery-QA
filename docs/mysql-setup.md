# MySQL Setup

This project can run without MySQL, but enabling MySQL makes the demo stronger because chat, prediction, ingestion, and system events are persisted in real tables.

## 1. Install MySQL Server

Install MySQL Server 8.x for Windows. During installation, remember the admin user and password, usually:

```text
root
```

After installation, open a new PowerShell terminal and confirm:

```powershell
mysql --version
```

If `mysql` is not found, add the MySQL `bin` directory to PATH, usually similar to:

```text
C:\Program Files\MySQL\MySQL Server 8.0\bin
```

The setup script can also discover `mysql.exe` from a running Windows service such as `MySQL84`. In the current local setup, MySQL runs from:

```text
D:\MySQL\bin\mysql.exe
```

## 2. Create Project Database

From the project root:

```powershell
.\scripts\setup_mysql.ps1 -WriteEnv
```

The script asks for:

- MySQL admin user, usually `root`. `MySQL84` is the Windows service name, not the database user.
- MySQL admin password.
- New project user password for `battery_qa_user`.

It creates:

- Database: `battery_qa`
- User: `battery_qa_user`
- Local `.env` MySQL settings

## 3. Verify

Restart the backend, then check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Expected:

```json
{
  "mysql_configured": true,
  "mysql_available": true
}
```

After using the app, inspect records:

```powershell
mysql -u battery_qa_user -p battery_qa
```

```sql
SHOW TABLES;
SELECT event_type, created_at FROM system_events ORDER BY created_at DESC LIMIT 5;
SELECT id, created_at, citation_count FROM chat_records ORDER BY id DESC LIMIT 5;
SELECT id, file_name, method FROM prediction_records ORDER BY id DESC LIMIT 5;
```

## Quick View for Beginners

If you are not comfortable with MySQL yet, use the frontend first: the right panel shows table counts and recent chat/prediction records in real time.

You can also use these copy-paste commands from the project root. They read the database password from local `.env` and do not print it:

```powershell
$envMap = @{}
Get-Content .env | ForEach-Object {
  if ($_ -match '^([^#=]+)=(.*)$') { $envMap[$matches[1]] = $matches[2] }
}
$env:MYSQL_PWD=$envMap['MYSQL_PASSWORD']
& 'D:\MySQL\bin\mysql.exe' -h 127.0.0.1 -P 3306 -u $envMap['MYSQL_USER'] $envMap['MYSQL_DATABASE'] -e "SHOW TABLES; SELECT COUNT(*) AS system_events FROM system_events; SELECT COUNT(*) AS chat_records FROM chat_records; SELECT COUNT(*) AS prediction_records FROM prediction_records;"
Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
```

To inspect recent questions:

```powershell
$envMap = @{}
Get-Content .env | ForEach-Object {
  if ($_ -match '^([^#=]+)=(.*)$') { $envMap[$matches[1]] = $matches[2] }
}
$env:MYSQL_PWD=$envMap['MYSQL_PASSWORD']
& 'D:\MySQL\bin\mysql.exe' -h 127.0.0.1 -P 3306 -u $envMap['MYSQL_USER'] $envMap['MYSQL_DATABASE'] -e "SELECT id, created_at, LEFT(question, 80) AS question, citation_count FROM chat_records ORDER BY id DESC LIMIT 10;"
Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
```

## What MySQL Stores

- `system_events`: health checks, document search, chat, prediction, and ingest events.
- `chat_records`: user question, generated answer, citation count, and citation payload.
- `prediction_records`: uploaded file name, prediction method, point counts, and metrics.
- `ingest_runs`: paper count, chunk count, vectorstore path, and ingest payload.
