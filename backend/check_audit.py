import sqlite3

connection = sqlite3.connect("truth_checker.db")

result = connection.execute("""
    SELECT action, outcome, details
    FROM security_audit_logs
    ORDER BY created_at DESC
    LIMIT 1
""").fetchone()

print("Latest security audit event:")
print(result)

connection.close()