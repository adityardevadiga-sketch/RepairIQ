@echo off
if not exist "D:\repairiq_mongo_data" mkdir "D:\repairiq_mongo_data"
echo Starting MongoDB on 127.0.0.1:27017 (dbpath=D:\repairiq_mongo_data)...
"C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe" --dbpath "D:\repairiq_mongo_data" --port 27017 --bind_ip 127.0.0.1
