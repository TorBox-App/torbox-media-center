from tinydb import TinyDB
import threading
import logging

db_connections = {}
db_locks = {}
global_lock = threading.Lock()

def getDatabase(name: str = "db"):
    """
    Returns the TinyDB database instance with thread-safe storage.
    Uses a connection pool pattern to avoid creating multiple connections.
    """
    global db_connections, db_locks # global cause I'm lazy
    
    with global_lock:
        if name not in db_connections:
            try:
                db_connections[name] = TinyDB(f"{name}.json")
                db_locks[name] = threading.Lock()
            except Exception as e:
                logging.error(f"Error connecting to the database: {e}")
                return None
    
    return db_connections[name]

def getDatabaseLock(name: str = "db"):
    """
    Returns the lock for the specified database.
    """
    global db_locks
    
    getDatabase(name)
    return db_locks.get(name)

def replaceData(data: list[dict], type: str):
    """
    Replaces everything in the database with the given data, with thread safety.
    """
    db = getDatabase(type)
    db_lock = getDatabaseLock(type)
    
    if db is None or db_lock is None:
        return False, "Database connection failed."
    
    with db_lock:
        try:
            db.truncate()
            db.insert_multiple(data)
            return True, "Data replaced successfully."
        except Exception as e:
            return False, f"Error replacing data. {e}"
    
def getAllData(type: str):
    """
    Retrieves all data from the database with thread safety.
    """
    db = getDatabase(type)
    db_lock = getDatabaseLock(type)
    
    if db is None or db_lock is None:
        return None, False, "Database connection failed."
    
    with db_lock:
        try:
            data = db.all()
            return data, True, "Data retrieved successfully."
        except Exception as e:
            return None, False, f"Error retrieving data. {e}"

def closeDatabase(name: str = "db"):
    """
    Closes a database connection and removes it from the cache.
    """
    global db_connections, db_locks
    
    with global_lock:
        if name in db_connections:
            try:
                db_connections[name].close()
                del db_connections[name]
                del db_locks[name]
                return True, "Database closed successfully."
            except Exception as e:
                return False, f"Error closing database: {e}"
        return True, "Database was not open."

def closeAllDatabases():
    """
    Closes all database connections.
    """
    global db_connections, db_locks
    
    with global_lock:
        closed_count = 0
        for name in list(db_connections.keys()):
            try:
                db_connections[name].close()
                closed_count += 1
            except Exception as e:
                logging.error(f"Error closing database {name}: {e}")
        
        db_connections.clear()
        db_locks.clear()
        return True, f"Closed {closed_count} database connections."