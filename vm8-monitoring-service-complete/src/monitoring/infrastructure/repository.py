import asyncio
import oracledb
from monitoring.domain.entities import Heartbeat, MonitoredService, MonitoringAlert, ServiceSnapshot
from monitoring.domain.enums import AlertSeverity, AlertStatus, ServiceStatus

class OracleMonitoringRepository:
    """Repository Pattern; operaciones bloqueantes se envían a un thread."""
    def __init__(self, pool: oracledb.ConnectionPool) -> None:
        self.pool = pool
    async def list_services(self): return await asyncio.to_thread(self._list_services)
    def _list_services(self):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute("SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services ORDER BY service_name")
            return [MonitoredService(x[0],x[1],x[2],x[3],x[4]=='Y') for x in q]
    async def get_service(self,name): return await asyncio.to_thread(self._get_service,name)
    def _get_service(self,name):
        with self.pool.acquire() as c, c.cursor() as q:
            q.execute("SELECT service_id,service_name,base_url,health_path,enabled FROM monitored_services WHERE service_name=:name",name=name);x=q.fetchone()
            return None if not x else MonitoredService(x[0],x[1],x[2],x[3],x[4]=='Y')
    async def get_snapshot(self,name): return await asyncio.to_thread(self._get_snapshot,name)
    def _get_snapshot(self,name):
        with self.pool.acquire() as c,c.cursor() as q:
            q.execute("SELECT service_name,current_status,last_check_at,last_heartbeat_at,response_time_ms,consecutive_failures,detail FROM monitored_services WHERE service_name=:name",name=name);x=q.fetchone()
            return None if not x else ServiceSnapshot(x[0],ServiceStatus(x[1]),x[2],x[3],x[4],x[5],x[6])
    async def save_snapshot(self,s): await asyncio.to_thread(self._save_snapshot,s)
    def _save_snapshot(self,s):
        with self.pool.acquire() as c,c.cursor() as q:
            q.execute("UPDATE monitored_services SET current_status=:status,last_check_at=:checked,last_heartbeat_at=:heartbeat,response_time_ms=:latency,consecutive_failures=:failures,detail=:detail,updated_at=SYSTIMESTAMP WHERE service_name=:name",status=s.status.value,checked=s.last_check_at,heartbeat=s.last_heartbeat_at,latency=s.response_time_ms,failures=s.consecutive_failures,detail=s.detail,name=s.service_name);c.commit()
    async def save_heartbeat(self,h): await asyncio.to_thread(self._save_heartbeat,h)
    def _save_heartbeat(self,h):
        with self.pool.acquire() as c,c.cursor() as q:
            q.execute("INSERT INTO service_heartbeats(service_id,instance_id,occurred_at,metadata_json) SELECT service_id,:instance,:occurred,:metadata FROM monitored_services WHERE service_name=:name",instance=h.instance_id,occurred=h.occurred_at,metadata=h.metadata_json,name=h.service_name);c.commit()
    async def record_transition(self,name,old,new,reason): return await asyncio.to_thread(self._record_transition,name,old,new,reason)
    def _record_transition(self,name,old,new,reason):
        with self.pool.acquire() as c,c.cursor() as q:
            out=q.var(int);q.execute("INSERT INTO service_status_history(service_id,previous_status,new_status,reason) SELECT service_id,:old,:new,:reason FROM monitored_services WHERE service_name=:name RETURNING history_id INTO :out",old=old.value,new=new.value,reason=reason[:500],name=name,out=out);c.commit();return int(out.getvalue()[0])
    async def open_alert(self,name,message,critical): return await asyncio.to_thread(self._open_alert,name,message,critical)
    def _open_alert(self,name,message,critical):
        with self.pool.acquire() as c,c.cursor() as q:
            out=q.var(int);q.execute("INSERT INTO monitoring_alerts(service_id,severity,status,message) SELECT service_id,:severity,'OPEN',:message FROM monitored_services WHERE service_name=:name",severity='CRITICAL' if critical else 'WARNING',message=message[:500],name=name);c.commit();return 0
    async def resolve_open_alerts(self,name): await asyncio.to_thread(self._resolve,name)
    def _resolve(self,name):
        with self.pool.acquire() as c,c.cursor() as q:q.execute("UPDATE monitoring_alerts SET status='RESOLVED',resolved_at=SYSTIMESTAMP WHERE status='OPEN' AND service_id=(SELECT service_id FROM monitored_services WHERE service_name=:name)",name=name);c.commit()
    async def list_alerts(self,only_open,limit,offset): return await asyncio.to_thread(self._list_alerts,only_open,limit,offset)
    def _list_alerts(self,only_open,limit,offset):
        sql="SELECT alert_id,s.service_name,a.severity,a.status,a.message,a.opened_at,a.resolved_at FROM monitoring_alerts a JOIN monitored_services s ON s.service_id=a.service_id WHERE (:only_open=0 OR a.status='OPEN') ORDER BY a.opened_at DESC OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY"
        with self.pool.acquire() as c,c.cursor() as q:q.execute(sql,only_open=1 if only_open else 0,offset=offset,limit=limit);return [MonitoringAlert(x[0],x[1],AlertSeverity(x[2]),AlertStatus(x[3]),x[4],x[5],x[6]) for x in q]
    async def list_history(self,name,limit,offset): return await asyncio.to_thread(self._list_history,name,limit,offset)
    def _list_history(self,name,limit,offset):
        sql="SELECT h.history_id,s.service_name,h.previous_status,h.new_status,h.reason,h.changed_at FROM service_status_history h JOIN monitored_services s ON s.service_id=h.service_id WHERE (:name IS NULL OR s.service_name=:name) ORDER BY h.changed_at DESC OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY"
        with self.pool.acquire() as c,c.cursor() as q:q.execute(sql,name=name,offset=offset,limit=limit);return [dict(history_id=x[0],service_name=x[1],previous_status=x[2],new_status=x[3],reason=x[4],changed_at=x[5]) for x in q]

class MemoryMonitoringRepository:
    def __init__(self, services): self.services={s.service_name:s for s in services};self.snapshots={};self.heartbeats=[];self.transitions=[];self.alerts=[]
    async def list_services(self): return list(self.services.values())
    async def get_service(self,n): return self.services.get(n)
    async def get_snapshot(self,n): return self.snapshots.get(n)
    async def save_snapshot(self,s): self.snapshots[s.service_name]=s
    async def save_heartbeat(self,h): self.heartbeats.append(h)
    async def record_transition(self,*x): self.transitions.append(x);return len(self.transitions)
    async def open_alert(self,*x): self.alerts.append(x);return len(self.alerts)
    async def resolve_open_alerts(self,n): pass
    async def list_alerts(self,*x): return []
    async def list_history(self,*x): return []
