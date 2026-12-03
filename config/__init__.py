# Nếu máy không cài được mysqlclient, có thể dùng PyMySQL thay thế
# (pip install pymysql). Khối này tự nhận ra và bật chế độ tương thích.
try:
    import MySQLdb  # noqa: F401
except ImportError:
    try:
        import pymysql

        pymysql.version_info = (2, 2, 1, "final", 0)  # Django yêu cầu mysqlclient >= 2.2.1
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
