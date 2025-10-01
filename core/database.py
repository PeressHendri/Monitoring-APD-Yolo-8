import sqlite3
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from contextlib import contextmanager
import os


class APDDatabase:
    """Database manager untuk APD monitoring system"""
    
    def __init__(self, db_path: str = "apd_monitoring.db"):
        """Initialize database connection"""
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Table untuk violations
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS violations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    person_id TEXT NOT NULL,
                    violation_type TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    bbox_x1 INTEGER,
                    bbox_y1 INTEGER,
                    bbox_x2 INTEGER,
                    bbox_y2 INTEGER,
                    image_path TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Table untuk daily statistics
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS daily_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL UNIQUE,
                    total_violations INTEGER DEFAULT 0,
                    helmet_violations INTEGER DEFAULT 0,
                    vest_violations INTEGER DEFAULT 0,
                    strap_violations INTEGER DEFAULT 0,
                    total_detections INTEGER DEFAULT 0,
                    helmet_detections INTEGER DEFAULT 0,
                    vest_detections INTEGER DEFAULT 0,
                    compliance_rate REAL DEFAULT 0.0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Table untuk system logs
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    module TEXT,
                    details TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Table untuk session data
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL UNIQUE,
                    start_time REAL NOT NULL,
                    end_time REAL,
                    total_frames INTEGER DEFAULT 0,
                    total_violations INTEGER DEFAULT 0,
                    avg_fps REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'active',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Index untuk performa
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_violations_timestamp ON violations(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_violations_person_id ON violations(person_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_daily_stats_date ON daily_stats(date)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_session_id ON sessions(session_id)')
            
            conn.commit()
    
    @contextmanager
    def get_connection(self):
        """Context manager untuk database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
        finally:
            conn.close()
    
    def log_violation(self, person_id: str, violation_type: str, confidence: float, 
                     bbox: Tuple[int, int, int, int] = None, image_path: str = None) -> int:
        """Log violation ke database"""
        timestamp = time.time()
        bbox_x1, bbox_y1, bbox_x2, bbox_y2 = bbox if bbox else (None, None, None, None)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO violations 
                (timestamp, person_id, violation_type, confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, image_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (timestamp, person_id, violation_type, confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, image_path))
            
            violation_id = cursor.lastrowid
            conn.commit()
            
            # Update daily stats
            self._update_daily_stats(timestamp)
            
            return violation_id
    
    def get_violations(self, limit: int = 100, offset: int = 0, 
                      start_date: str = None, end_date: str = None) -> List[Dict]:
        """Get violations dengan filter"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            query = '''
                SELECT id, timestamp, person_id, violation_type, confidence, 
                       bbox_x1, bbox_y1, bbox_x2, bbox_y2, image_path, created_at
                FROM violations
            '''
            params = []
            
            conditions = []
            if start_date:
                conditions.append("date(timestamp, 'unixepoch') >= ?")
                params.append(start_date)
            if end_date:
                conditions.append("date(timestamp, 'unixepoch') <= ?")
                params.append(end_date)
            
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            
            query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            return [dict(row) for row in rows]
    
    def get_violation_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get violation statistics untuk periode tertentu"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Total violations
            cursor.execute('''
                SELECT COUNT(*) as total,
                       SUM(CASE WHEN violation_type LIKE '%Helmet%' THEN 1 ELSE 0 END) as helmet_violations,
                       SUM(CASE WHEN violation_type LIKE '%Vest%' THEN 1 ELSE 0 END) as vest_violations,
                       SUM(CASE WHEN violation_type LIKE '%Strap%' THEN 1 ELSE 0 END) as strap_violations
                FROM violations 
                WHERE timestamp >= ? AND timestamp <= ?
            ''', (start_date.timestamp(), end_date.timestamp()))
            
            stats = dict(cursor.fetchone())
            
            # Daily breakdown
            cursor.execute('''
                SELECT date(timestamp, 'unixepoch') as date,
                       COUNT(*) as daily_violations,
                       SUM(CASE WHEN violation_type LIKE '%Helmet%' THEN 1 ELSE 0 END) as daily_helmet,
                       SUM(CASE WHEN violation_type LIKE '%Vest%' THEN 1 ELSE 0 END) as daily_vest,
                       SUM(CASE WHEN violation_type LIKE '%Strap%' THEN 1 ELSE 0 END) as daily_strap
                FROM violations 
                WHERE timestamp >= ? AND timestamp <= ?
                GROUP BY date(timestamp, 'unixepoch')
                ORDER BY date DESC
            ''', (start_date.timestamp(), end_date.timestamp()))
            
            daily_stats = [dict(row) for row in cursor.fetchall()]
            
            return {
                'total_violations': stats['total'] or 0,
                'helmet_violations': stats['helmet_violations'] or 0,
                'vest_violations': stats['vest_violations'] or 0,
                'strap_violations': stats['strap_violations'] or 0,
                'daily_breakdown': daily_stats,
                'period_days': days
            }
    
    def _update_daily_stats(self, timestamp: float):
        """Update daily statistics"""
        date_str = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d')
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get current day's violations
            start_of_day = datetime.fromtimestamp(timestamp).replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_day = start_of_day + timedelta(days=1)
            
            cursor.execute('''
                SELECT COUNT(*) as total,
                       SUM(CASE WHEN violation_type LIKE '%Helmet%' THEN 1 ELSE 0 END) as helmet,
                       SUM(CASE WHEN violation_type LIKE '%Vest%' THEN 1 ELSE 0 END) as vest,
                       SUM(CASE WHEN violation_type LIKE '%Strap%' THEN 1 ELSE 0 END) as strap
                FROM violations 
                WHERE timestamp >= ? AND timestamp < ?
            ''', (start_of_day.timestamp(), end_of_day.timestamp()))
            
            stats = cursor.fetchone()
            
            # Insert or update daily stats
            cursor.execute('''
                INSERT OR REPLACE INTO daily_stats 
                (date, total_violations, helmet_violations, vest_violations, strap_violations, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (date_str, stats[0] or 0, stats[1] or 0, stats[2] or 0, stats[3] or 0))
            
            conn.commit()
    
    def log_system_event(self, level: str, message: str, module: str = None, details: str = None):
        """Log system event"""
        timestamp = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO system_logs (timestamp, level, message, module, details)
                VALUES (?, ?, ?, ?, ?)
            ''', (timestamp, level, message, module, details))
            conn.commit()
    
    def get_system_logs(self, level: str = None, limit: int = 100) -> List[Dict]:
        """Get system logs dengan filter"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            query = '''
                SELECT id, timestamp, level, message, module, details, created_at
                FROM system_logs
            '''
            params = []
            
            if level:
                query += " WHERE level = ?"
                params.append(level)
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            return [dict(row) for row in rows]
    
    def create_session(self, session_id: str) -> int:
        """Create new session"""
        timestamp = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO sessions (session_id, start_time, status)
                VALUES (?, ?, 'active')
            ''', (session_id, timestamp))
            
            session_db_id = cursor.lastrowid
            conn.commit()
            return session_db_id
    
    def update_session(self, session_id: str, **kwargs):
        """Update session data"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Build dynamic update query
            set_clauses = []
            params = []
            
            for key, value in kwargs.items():
                if key in ['total_frames', 'total_violations', 'avg_fps', 'status']:
                    set_clauses.append(f"{key} = ?")
                    params.append(value)
            
            if set_clauses:
                params.append(session_id)
                query = f"UPDATE sessions SET {', '.join(set_clauses)} WHERE session_id = ?"
                cursor.execute(query, params)
                conn.commit()
    
    def end_session(self, session_id: str):
        """End session"""
        timestamp = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE sessions 
                SET end_time = ?, status = 'ended'
                WHERE session_id = ?
            ''', (timestamp, session_id))
            conn.commit()
    
    def get_session_stats(self, session_id: str = None) -> Dict[str, Any]:
        """Get session statistics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            if session_id:
                cursor.execute('''
                    SELECT * FROM sessions WHERE session_id = ?
                ''', (session_id,))
                row = cursor.fetchone()
                return dict(row) if row else {}
            else:
                # Get all sessions summary
                cursor.execute('''
                    SELECT COUNT(*) as total_sessions,
                           AVG(total_frames) as avg_frames,
                           AVG(total_violations) as avg_violations,
                           AVG(avg_fps) as avg_fps
                    FROM sessions WHERE status = 'ended'
                ''')
                return dict(cursor.fetchone())
    
    def cleanup_old_data(self, days_to_keep: int = 30):
        """Cleanup old data"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        cutoff_timestamp = cutoff_date.timestamp()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Cleanup old violations
            cursor.execute('DELETE FROM violations WHERE timestamp < ?', (cutoff_timestamp,))
            violations_deleted = cursor.rowcount
            
            # Cleanup old system logs
            cursor.execute('DELETE FROM system_logs WHERE timestamp < ?', (cutoff_timestamp,))
            logs_deleted = cursor.rowcount
            
            # Cleanup old daily stats
            cutoff_date_str = cutoff_date.strftime('%Y-%m-%d')
            cursor.execute('DELETE FROM daily_stats WHERE date < ?', (cutoff_date_str,))
            stats_deleted = cursor.rowcount
            
            conn.commit()
            
            return {
                'violations_deleted': violations_deleted,
                'logs_deleted': logs_deleted,
                'stats_deleted': stats_deleted
            }
    
    def get_database_info(self) -> Dict[str, Any]:
        """Get database information"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get table sizes
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            table_info = {}
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                table_info[table] = count
            
            # Get database file size
            db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            
            return {
                'database_path': self.db_path,
                'database_size_mb': round(db_size / (1024 * 1024), 2),
                'table_counts': table_info,
                'total_tables': len(tables)
            }
