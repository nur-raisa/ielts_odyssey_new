const {useState,useEffect,useContext,createContext,useRef}=React;
const Ctx=createContext(); const useC=()=>useContext(Ctx);
const MODS=['Listening','Reading','Writing','Speaking'];
const NAV={
 student:[['dashboard','Dashboard'],['resources','IELTS Resources'],['tests','Practice Tests'],['booking','Mock Test Booking'],['plan','My Study Plan'],['performance','My Performance'],['bookmarks','My Bookmarks'],['profile','My Profile']],
 teacher:[['dashboard','Dashboard'],['resources','Manage Resources'],['tests','Manage Practice Tests'],['mocks','Mock Test Management'],['students','Student List'],['performance','Student Performance'],['profile','My Profile']],
 admin:[['dashboard','Dashboard'],['users','User Management'],['teachers','Teacher Management'],['students','Student Management'],['resources','Resource Management'],['mocks','Mock Test Management'],['reports','Reports & Analytics'],['settings','Settings']]};

/* ---------- helpers ---------- */
const BAND_OPTS=Array.from({length:19},(_,i)=>(i/2).toFixed(1));
const todayStr=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
const ieltsOverall=(a)=>{const m=a.reduce((x,y)=>x+y,0)/4,w=Math.floor(m),f=m-w;return f<0.25?w:f<0.75?w+0.5:w+1};
const fmtDT=s=>s?s.replace('T',' ').slice(0,16):'';
const fmtBand=v=>v==null||v===''?'—':Number(v).toFixed(1);

function useApi(path){
 const [s,setS]=useState({data:null,loading:path!==null,error:''}),[n,setN]=useState(0);
 useEffect(()=>{let live=true;if(path===null){setS({data:null,loading:false,error:''});return}
  setS(x=>({...x,loading:true,error:''}));
  api(path).then(d=>live&&setS({data:d,loading:false,error:''})).catch(e=>live&&setS(x=>({...x,loading:false,error:e.message})));
  return()=>{live=false}},[path,n]);
 return {...s,reload:()=>setN(x=>x+1)};
}
const Loading=()=><div className="card text-center muted">Loading…</div>;
const ErrorBox=({r})=><div className="card text-center"><div className="text-red-600 text-sm mb-2">{r.error}</div><button className="btn2" onClick={r.reload}>Try again</button></div>;
const gate=r=>(r.loading&&!r.data)?<Loading/>:(r.error&&!r.data)?<ErrorBox r={r}/>:null;

/* ---------- reusable components ---------- */
const Stat=({label,value})=><div className="card"><div className="muted text-sm">{label}</div><div className="text-2xl font-semibold text-red-600">{value}</div></div>;
const Empty=({text})=><div className="card text-center muted">{text}</div>;
const Title=({children})=><h1 className="text-xl font-semibold mb-4">{children}</h1>;
const Progress=({v})=><div className="bar"><i style={{width:v+'%'}}/></div>;
const ModuleCards=({scores})=><div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{MODS.map((m,i)=><div key={m} className="card"><div className="flex justify-between text-sm mb-2"><span>{m}</span><b>{scores[i]}%</b></div><Progress v={scores[i]}/></div>)}</div>;
const InputType={number:'number',password:'password',date:'date',time:'time'};

function Crud({items,fields,cols,onSave,onDelete,extra,readOnly,addLabel='Add new'}){
 const {notify}=useC();
 const [form,setForm]=useState(null),[err,setErr]=useState({}),[formErr,setFormErr]=useState(''),[busy,setBusy]=useState(false);
 const submit=async e=>{e.preventDefault();const er={};
  fields.forEach(f=>{const v=form[f.k];
   if(f.req&&!String(v??'').trim())er[f.k]='Required';
   else if(f.type==='email'&&!/^\S+@\S+\.\S+$/.test(v||''))er[f.k]='Enter a valid email';
   else if(f.type==='number'&&(isNaN(v)||+v<=0))er[f.k]='Enter a positive number'});
  setErr(er);setFormErr('');if(Object.keys(er).length)return;
  setBusy(true);try{await onSave(form);setForm(null)}catch(ex){setFormErr(ex.message)}finally{setBusy(false)}};
 const del=async it=>{if(!window.confirm('Delete "'+(it.name||it.title||it.date)+'"? This cannot be undone.'))return;
  try{await onDelete(it)}catch(ex){notify(ex.message,'err')}};
 return <div>
  {!readOnly&&<div className="mb-3"><button className="btn" onClick={()=>{setForm(Object.fromEntries(fields.map(f=>[f.k,f.options?f.options[0]:(f.def??'')])));setErr({});setFormErr('')}}>{addLabel}</button></div>}
  {form&&<form onSubmit={submit} className="card mb-4 grid sm:grid-cols-2 gap-3">
   {fields.map(f=><label key={f.k} className="text-sm">{f.label}
    {f.options?<select className="inp mt-1" value={form[f.k]} onChange={e=>setForm({...form,[f.k]:e.target.value})}>{f.options.map(o=><option key={o}>{o}</option>)}</select>
    :<input className="inp mt-1" type={InputType[f.type]||'text'} autoComplete={f.type==='password'?'new-password':undefined} value={form[f.k]??''} onChange={e=>setForm({...form,[f.k]:e.target.value})}/>}
    {err[f.k]&&<span className="text-red-600 text-xs">{err[f.k]}</span>}</label>)}
   {formErr&&<div className="sm:col-span-2 text-red-600 text-sm">{formErr}</div>}
   <div className="sm:col-span-2 flex gap-2"><button className="btn" disabled={busy}>{busy?'Saving…':'Save'}</button><button type="button" className="btn2" onClick={()=>setForm(null)}>Cancel</button></div></form>}
  {items.length===0?<Empty text="Nothing here yet."/>:
  <div className="card overflow-x-auto p-0"><table className="w-full"><thead><tr>{cols.map(c=><th key={c[0]}>{c[1]}</th>)}<th></th></tr></thead><tbody>
   {items.map(it=><tr key={it.id}>{cols.map(c=><td key={c[0]}>{c[2]?c[2](it):String(it[c[0]]??'')}</td>)}
    <td className="whitespace-nowrap text-right">{extra&&extra(it)}{!readOnly&&<><button className="btn2 mr-1" onClick={()=>{setForm({...it});setErr({});setFormErr('')}}>Edit</button><button className="btn2" onClick={()=>del(it)}>Delete</button></>}</td></tr>)}
  </tbody></table></div>}
 </div>;
}

/* ---------- shared role pages ---------- */
function ResourcesCrud(){
 const {notify}=useC(); const r=useApi('/api/resources'); const g=gate(r); if(g)return g;
 const save=async f=>{const body={title:f.title,module:f.module,type:f.type,url:(f.url||'').trim()||null,description:(f.description||'').trim()||null};
  await api(f.id?'/api/resources/'+f.id:'/api/resources',{method:f.id?'PUT':'POST',body});notify(f.id?'Resource updated.':'Resource added.');r.reload()};
 return <><Title>Learning Resources</Title><Crud items={r.data} onSave={save}
  onDelete={async x=>{await api('/api/resources/'+x.id,{method:'DELETE'});notify('Resource deleted.');r.reload()}}
  fields={[{k:'title',label:'Title',req:1},{k:'module',label:'Module',options:MODS},{k:'type',label:'Type',options:['Video','Notes','Study material','Practice']},{k:'url',label:'Link (https://…, optional)'},{k:'description',label:'Description (optional)'}]}
  cols={[['title','Title'],['module','Module'],['type','Type'],['url','Link',x=>x.url?<a className="text-red-600 underline" href={x.url} target="_blank" rel="noopener">Open</a>:'—']]}/></>;
}
function TestsCrud(){
 const {notify}=useC(); const r=useApi('/api/practice-tests'); const g=gate(r); if(g)return g;
 const save=async f=>{const body={title:f.title,module:f.module,duration:+f.duration,url:(f.url||'').trim()||null};
  await api(f.id?'/api/practice-tests/'+f.id:'/api/practice-tests',{method:f.id?'PUT':'POST',body});notify(f.id?'Test updated.':'Test added.');r.reload()};
 return <><Title>Practice Tests</Title><Crud items={r.data} onSave={save} onDelete={async t=>{await api('/api/practice-tests/'+t.id,{method:'DELETE'});notify('Test deleted.');r.reload()}}
  fields={[{k:'title',label:'Title',req:1},{k:'module',label:'Module',options:MODS},{k:'duration',label:'Duration (minutes)',type:'number',req:1},{k:'url',label:'Test link (https://…, optional)'}]}
  cols={[['title','Title'],['module','Module'],['duration','Minutes']]}/></>;
}
function UsersCrud({role,title}){
 const {notify,user:me}=useC(); const r=useApi('/api/admin/users'+(role?'?role='+role:'')); const g=gate(r); if(g)return g;
 const save=async f=>{
  if(f.id){const body={name:f.name,email:f.email};if(!role)body.role=f.role;if(f.password)body.password=f.password;
   await api('/api/admin/users/'+f.id,{method:'PUT',body});notify('User updated.')}
  else{await api('/api/admin/users',{method:'POST',body:{name:f.name,email:f.email,role:role||f.role,password:f.password||''}});notify('User created.')}
  r.reload()};
 const fields=[{k:'name',label:'Full name',req:1},{k:'email',label:'Email',type:'email',req:1}];
 if(!role)fields.push({k:'role',label:'Role',options:['student','teacher','admin']});
 fields.push({k:'password',label:'Password (min 8 characters; leave blank on edit to keep)',type:'password'});
 const toggle=async u=>{try{await api('/api/admin/users/'+u.id+'/status',{method:'PATCH',body:{is_active:!u.is_active}});notify(u.is_active?'User deactivated.':'User activated.');r.reload()}catch(e){notify(e.message,'err')}};
 return <><Title>{title}</Title><Crud items={r.data} fields={fields} onSave={save} onDelete={async u=>{await api('/api/admin/users/'+u.id,{method:'DELETE'});notify('User deleted.');r.reload()}}
  cols={[['name','Name'],['email','Email'],['role','Role'],['active','Status',u=>u.is_active?'Active':'Inactive']]}
  extra={u=>u.id!==me.id&&<button className="btn2 mr-1" onClick={()=>toggle(u)}>{u.is_active?'Deactivate':'Activate'}</button>}/></>;
}
function Profile(){
 const {user,setUser,notify}=useC(); const r=useApi('/api/profile');
 const [f,setF]=useState(null),[err,setErr]=useState({}),[busy,setBusy]=useState(false),[ok,setOk]=useState(false);
 const [pw,setPw]=useState({current_password:'',new_password:'',confirm:''}),[pwErr,setPwErr]=useState('');
 useEffect(()=>{if(r.data){const d=r.data,s=x=>x==null?'':String(x);
  setF({name:d.name,email:d.email,has_previous_ielts:d.has_previous_ielts?'Yes':'No',previous_overall:d.previous_overall==null?'':d.previous_overall.toFixed(1),
   listening_band:d.listening_band==null?'':d.listening_band.toFixed(1),reading_band:d.reading_band==null?'':d.reading_band.toFixed(1),
   writing_band:d.writing_band==null?'':d.writing_band.toFixed(1),speaking_band:d.speaking_band==null?'':d.speaking_band.toFixed(1),
   target_band:d.target_band==null?'':d.target_band.toFixed(1),test_date:d.test_date||'',prep_level:d.prep_level||'',daily_study_hours:s(d.daily_study_hours)})}},[r.data]);
 const g=gate(r); if(g||!f)return g||<Loading/>;
 const stu=user.role==='student', band=v=>v===''?null:+v;
 const submit=async e=>{e.preventDefault();const er={};if(!f.name.trim())er.name='Required';if(!/^\S+@\S+\.\S+$/.test(f.email))er.email='Enter a valid email';
  if(stu){if(f.daily_study_hours!==''&&(isNaN(f.daily_study_hours)||+f.daily_study_hours<0.5||+f.daily_study_hours>16))er.daily_study_hours='Enter hours between 0.5 and 16';
   if(f.target_band!==''&&+f.target_band<4)er.target_band='Target band must be at least 4.0'}
  setErr(er);setOk(false);if(Object.keys(er).length)return;
  const body={name:f.name.trim(),email:f.email.trim()};
  if(stu)Object.assign(body,{has_previous_ielts:f.has_previous_ielts==='Yes',previous_overall:f.has_previous_ielts==='Yes'?band(f.previous_overall):null,
   listening_band:band(f.listening_band),reading_band:band(f.reading_band),writing_band:band(f.writing_band),speaking_band:band(f.speaking_band),
   target_band:band(f.target_band),test_date:f.test_date||null,prep_level:f.prep_level||null,daily_study_hours:f.daily_study_hours===''?null:+f.daily_study_hours});
  setBusy(true);try{const d=await api('/api/profile',{method:'PUT',body});setUser({...user,name:d.name,email:d.email});setOk(true);notify('Profile saved.');r.reload()}catch(ex){notify(ex.message,'err')}finally{setBusy(false)}};
 const sel=(k,label,opts)=><label key={k} className="text-sm">{label}<select className="inp mt-1" value={f[k]} onChange={e=>setF({...f,[k]:e.target.value})}>{opts.map(o=><option key={o} value={o}>{o===''?'Not set':o}</option>)}</select>{err[k]&&<span className="text-red-600 text-xs">{err[k]}</span>}</label>;
 const submitPw=async e=>{e.preventDefault();setPwErr('');
  if(pw.new_password.length<8)return setPwErr('New password must be at least 8 characters.');
  if(pw.new_password!==pw.confirm)return setPwErr('Passwords do not match.');
  try{await api('/api/auth/password',{method:'PUT',body:{current_password:pw.current_password,new_password:pw.new_password}});setPw({current_password:'',new_password:'',confirm:''});notify('Password updated.')}catch(ex){setPwErr(ex.message)}};
 return <><Title>My Profile</Title><form noValidate onSubmit={submit} className={'card grid gap-3 '+(stu?'max-w-2xl sm:grid-cols-2':'max-w-md')}>
  {[['name','Full name'],['email','Email']].map(([k,l])=><label key={k} className="text-sm">{l}<input className="inp mt-1" value={f[k]} onChange={e=>setF({...f,[k]:e.target.value})}/>{err[k]&&<span className="text-red-600 text-xs">{err[k]}</span>}</label>)}
  {stu&&<>
   {sel('has_previous_ielts','Have you taken IELTS before?',['No','Yes'])}
   {f.has_previous_ielts==='Yes'?sel('previous_overall','Previous overall band (optional)',BAND_OPTS):<div/>}
   {sel('listening_band','Current Listening band',['',...BAND_OPTS])}{sel('reading_band','Current Reading band',['',...BAND_OPTS])}
   {sel('writing_band','Current Writing band',['',...BAND_OPTS])}{sel('speaking_band','Current Speaking band',['',...BAND_OPTS])}
   {sel('target_band','Target overall band',['',...BAND_OPTS.slice(8)])}
   <label className="text-sm">Expected test date<input className="inp mt-1" type="date" value={f.test_date} onChange={e=>setF({...f,test_date:e.target.value})}/></label>
   {sel('prep_level','Preparation level',['','Beginner','Intermediate','Upper-Intermediate','Advanced'])}
   <label className="text-sm">Daily study hours<input className="inp mt-1" type="number" step="0.5" min="0.5" max="16" value={f.daily_study_hours} onChange={e=>setF({...f,daily_study_hours:e.target.value})}/>{err.daily_study_hours&&<span className="text-red-600 text-xs">{err.daily_study_hours}</span>}</label></>}
  <div className={'text-sm muted '+(stu?'sm:col-span-2':'')}>Role: {user.role}</div><div className={stu?'sm:col-span-2':''}><button className="btn" disabled={busy}>{busy?'Saving…':'Save changes'}</button>{ok&&<span className="ml-3 text-sm text-red-600">Saved</span>}</div></form>
  <h2 className="font-semibold mt-6 mb-2">Change password</h2>
  <form onSubmit={submitPw} className="card max-w-md grid gap-3">
   <input className="inp" type="password" autoComplete="current-password" placeholder="Current password" value={pw.current_password} onChange={e=>setPw({...pw,current_password:e.target.value})}/>
   <input className="inp" type="password" autoComplete="new-password" placeholder="New password (min 8 characters)" value={pw.new_password} onChange={e=>setPw({...pw,new_password:e.target.value})}/>
   <input className="inp" type="password" autoComplete="new-password" placeholder="Confirm new password" value={pw.confirm} onChange={e=>setPw({...pw,confirm:e.target.value})}/>
   {pwErr&&<div className="text-red-600 text-sm">{pwErr}</div>}<div><button className="btn">Update password</button></div></form></>;
}
function Bookings({admin}){
 const {notify}=useC(); const [past,setPast]=useState(false); const r=useApi('/api/mock-tests?scope='+(past?'all':'upcoming')); const g=gate(r); if(g)return g;
 const save=async f=>{await api(f.id?'/api/mock-tests/'+f.id:'/api/mock-tests',{method:f.id?'PUT':'POST',body:{date:f.date,time:f.time,capacity:+f.capacity}});notify(f.id?'Session updated.':'Session added.');r.reload()};
 const cancel=async b=>{if(!window.confirm('Cancel '+b.name+"'s booking?"))return;try{await api('/api/mock-tests/bookings/'+b.booking_id,{method:'DELETE'});notify('Booking cancelled.');r.reload()}catch(e){notify(e.message,'err')}};
 return <><Title>Mock Test {admin?'Bookings':'Management'}</Title>
  <label className="text-sm muted flex gap-2 mb-3"><input type="checkbox" checked={past} onChange={e=>setPast(e.target.checked)}/>Include past sessions</label>
  <Crud readOnly={admin} items={r.data} onSave={save} onDelete={async s=>{await api('/api/mock-tests/'+s.id,{method:'DELETE'});notify('Session deleted.');r.reload()}} addLabel="Add slot"
   fields={[{k:'date',label:'Date',type:'date',req:1},{k:'time',label:'Time',type:'time',req:1},{k:'capacity',label:'Seats',type:'number',req:1,def:'1'}]}
   cols={[['date','Date'],['time','Time'],['seats','Seats',s=>s.booked+' / '+s.capacity],['by','Booked by',s=>s.bookings.length?s.bookings.map(b=>b.name).join(', '):'Available']]}
   extra={s=>s.bookings.map(b=><button key={b.booking_id} className="btn2 mr-1" onClick={()=>cancel(b)}>{s.bookings.length>1?'Cancel '+b.name.split(' ')[0]:'Cancel booking'}</button>)}/></>;
}

/* ---------- student pages ---------- */
function Leaderboard({rows}){return <div className="card"><div className="font-semibold text-sm mb-1">Leaderboard · top 5</div><div className="muted text-xs mb-3">Average overall band of each student's latest 3 results</div>
 {rows.length?rows.map(x=><div key={x.rank} className="flex justify-between text-sm py-1 border-b line"><span>{x.rank}. {x.name}</span><b>{x.average_overall.toFixed(2)}</b></div>):<div className="muted text-sm">No results recorded yet.</div>}</div>}
function ResCard({r,children}){return <div className="card"><div className="soft rounded h-16 mb-2 flex items-center justify-center text-sm muted">{r.type}</div><div className="font-medium text-sm">{r.title}</div>{r.description&&<div className="muted text-xs mt-1">{r.description}</div>}{children}</div>}
const S={
 dashboard(){const {user}=useC();const r=useApi('/api/dashboard');const g=gate(r);if(g)return g;const d=r.data;const list=d.recent_resources.length?d.recent_resources:d.recommended_resources;
  return <><Title>Welcome back, {user.name.split(' ')[0]}</Title>
   <div className="grid sm:grid-cols-2 gap-3 mb-4"><div className="card"><div className="muted text-sm mb-2">Overall progress toward your target band</div><div className="text-2xl font-semibold text-red-600 mb-2">{d.overall_progress}%</div><Progress v={d.overall_progress}/>{d.target_band==null&&<div className="muted text-xs mt-2">Set your target band in My Profile to track progress.</div>}</div>
   <div className="card"><div className="muted text-sm mb-1">Upcoming mock test</div>{d.upcoming_booking?<div className="font-medium">{d.upcoming_booking.date} at {d.upcoming_booking.time}</div>:<div className="muted">No booking yet. Visit Mock Test Booking.</div>}</div></div>
   <div className="grid grid-cols-3 gap-3 mb-4"><Stat label="Target band" value={fmtBand(d.target_band)}/><Stat label="Days to test" value={d.days_to_test??'—'}/><Stat label="Plan tasks done" value={d.plan?d.plan.done+'/'+d.plan.total:'—'}/></div>
   <ModuleCards scores={d.modules.map(m=>m.percent)}/><h2 className="font-semibold mt-6 mb-2">{d.recent_resources.length?'Recently accessed':'Recommended for you'}</h2>
   {list.length?<div className="grid sm:grid-cols-3 gap-3">{list.map(x=><div key={x.id} className="card text-sm"><b>{x.title}</b><div className="muted">{x.module} · {x.type}</div></div>)}</div>:<Empty text="No resources viewed yet."/>}
   <div className="grid md:grid-cols-2 gap-3 mt-6"><div><h2 className="font-semibold mb-2">Recent activity</h2>{d.recent_activity.length?d.recent_activity.map((a,i)=><div key={i} className="card mb-2 text-sm">{a.message}<div className="muted text-xs">{fmtDT(a.at)}</div></div>):<Empty text="No activity yet."/>}</div>
   <div><h2 className="font-semibold mb-2">Top students</h2><Leaderboard rows={d.leaderboard}/></div></div></>},
 resources(){const {run}=useC();const [q,setQ]=useState(''),[dq,setDq]=useState(''),[type,setType]=useState('');
  useEffect(()=>{const t=setTimeout(()=>setDq(q.trim()),300);return()=>clearTimeout(t)},[q]);
  const r=useApi('/api/resources?q='+encodeURIComponent(dq)+(type?'&type='+encodeURIComponent(type):''));const g=gate(r);if(g)return g;
  const tog=async x=>{await run(()=>x.bookmark_id?api('/api/bookmarks/'+x.bookmark_id,{method:'DELETE'}):api('/api/bookmarks',{method:'POST',body:{resource_id:x.id}}),x.bookmark_id?'Bookmark removed.':'Bookmarked.');r.reload()};
  const open=async x=>{if(x.url)window.open(x.url,'_blank','noopener');await run(()=>api('/api/progress',{method:'POST',body:{resource_id:x.id,activity:'View'}}));if(!x.url)run(async()=>{throw new Error('No link has been added for this resource yet.')});r.reload()};
  const done=async x=>{await run(()=>api('/api/progress',{method:'POST',body:{resource_id:x.id,activity:'Complete'}}),'Marked as complete.');r.reload()};
  return <><Title>IELTS Resources</Title>
   <div className="flex flex-wrap gap-2 mb-4"><input className="inp" style={{maxWidth:260}} placeholder="Search resources…" value={q} onChange={e=>setQ(e.target.value)}/>
    <select className="inp" style={{maxWidth:180}} value={type} onChange={e=>setType(e.target.value)}><option value="">All types</option>{['Video','Notes','Study material','Practice'].map(t=><option key={t}>{t}</option>)}</select></div>
   {MODS.map(m=>{const rs=r.data.filter(x=>x.module===m);return <section key={m} className="mb-5"><h2 className="font-semibold mb-2">{m}</h2>
   {rs.length?<div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">{rs.map(x=><ResCard key={x.id} r={x}><div className="flex flex-wrap gap-2 mt-2 items-center"><button className="btn" onClick={()=>open(x)}>Open</button><button className="btn2" onClick={()=>tog(x)}>{x.bookmark_id?'Remove bookmark':'Bookmark'}</button>{x.completed?<span className="text-xs text-red-600">✓ Completed</span>:<button className="btn2" onClick={()=>done(x)}>Mark complete</button>}</div></ResCard>)}</div>:<Empty text={(dq||type)?'No '+m+' resources match your search.':'No '+m+' resources yet.'}/>}</section>})}</>},
 tests(){const {notify}=useC();const r=useApi('/api/practice-tests');const g=gate(r);if(g)return g;
  const start=t=>t.url?window.open(t.url,'_blank','noopener'):notify('No link has been attached to this test yet. Ask your teacher to add one.','err');
  return <><Title>Practice Tests</Title>{MODS.map(m=>{const ts=r.data.filter(t=>t.module===m);return <section key={m} className="mb-4"><h2 className="font-semibold mb-2">{m}</h2>
  {ts.length?ts.map(t=><div key={t.id} className="card mb-2 flex justify-between items-center"><div><div className="font-medium text-sm">{t.title}</div><div className="muted text-xs">{t.duration} minutes</div></div><button className="btn" onClick={()=>start(t)}>Start</button></div>):<Empty text="No tests available."/>}</section>})}</>},
 booking(){const {run}=useC();const r=useApi('/api/mock-tests'),h=useApi('/api/mock-tests/bookings');const g=gate(r)||gate(h);if(g)return g;
  const reload=()=>{r.reload();h.reload()};
  const book=async id=>{await run(()=>api('/api/mock-tests/'+id+'/book',{method:'POST'}),'Booked successfully.');reload()};
  const cancel=async id=>{await run(()=>api('/api/mock-tests/bookings/'+id,{method:'DELETE'}),'Booking cancelled.');reload()};
  const up=h.data.filter(b=>b.status==='Confirmed'&&b.is_upcoming),prev=h.data.filter(b=>!(b.status==='Confirmed'&&b.is_upcoming));
  return <><Title>Mock Test Booking</Title>
   {r.data.length?<div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">{r.data.map(s=><div key={s.id} className="card"><div className="font-medium">{s.date}</div><div className="muted text-sm mb-2">{s.time}{s.capacity>1&&' · '+s.seats_left+' of '+s.capacity+' seats left'}</div>
    {s.my_booking_id?<button className="btn2" onClick={()=>cancel(s.my_booking_id)}>Cancel my booking</button>:s.seats_left===0?<span className="muted text-sm">Booked</span>:<button className="btn" onClick={()=>book(s.id)}>Book slot</button>}</div>)}</div>:<Empty text="No slots available."/>}
   <h2 className="font-semibold mt-6 mb-2">My upcoming bookings</h2>
   {up.length?up.map(b=><div key={b.id} className="card mb-2 flex justify-between items-center text-sm"><span>{b.date} at {b.time}</span>{b.can_cancel?<button className="btn2" onClick={()=>cancel(b.id)}>Cancel</button>:<span className="muted text-xs">Too late to cancel</span>}</div>):<Empty text="You have no upcoming bookings."/>}
   <h2 className="font-semibold mt-6 mb-2">Previous bookings</h2>
   {prev.length?<div className="card overflow-x-auto p-0"><table className="w-full"><thead><tr><th>Date</th><th>Time</th><th>Status</th></tr></thead><tbody>{prev.map(b=><tr key={b.id}><td>{b.date}</td><td>{b.time}</td><td>{b.status==='Cancelled'?'Cancelled':'Attended'}</td></tr>)}</tbody></table></div>:<Empty text="No previous bookings."/>}</>},
 plan(){const {run}=useC();const r=useApi('/api/study-plans/active');const [busy,setBusy]=useState(false);const g=gate(r);if(g)return g;const p=r.data;
  const gen=async()=>{if(p&&!window.confirm('Generate a new plan from your current profile? Your existing plan will be archived.'))return;setBusy(true);await run(()=>api('/api/study-plans',{method:'POST',body:{}}),'Study plan generated.');setBusy(false);r.reload()};
  const toggle=async t=>{await run(()=>api('/api/study-plans/tasks/'+t.id,{method:'PATCH',body:{is_done:!t.done}}));r.reload()};
  const tasks=p?p.tasks:[],done=p?p.tasks_done:0;let lastWeek=0;
  return <><Title>My Study Plan</Title>
   <div className="card mb-3"><div className="flex justify-between items-center mb-2"><div className="text-sm">{done} of {tasks.length} tasks complete{p&&<span className="muted"> · target band {fmtBand(p.target_band)} · {p.start_date} to {p.end_date}</span>}</div><button className="btn2" disabled={busy} onClick={gen}>{busy?'Generating…':p?'Regenerate plan':'Generate my plan'}</button></div><Progress v={tasks.length?done/tasks.length*100:0}/><div className="muted text-xs mt-2">Plans use your profile (target band, test date, study hours) and latest results. Update them in My Profile first.</div></div>
   {tasks.length?tasks.map(t=>{const head=t.week!==lastWeek;lastWeek=t.week;return <React.Fragment key={t.id}>{head&&<div className="muted text-xs font-semibold mt-4 mb-1">WEEK {t.week}</div>}
    <label className="card mb-2 flex items-center gap-3 text-sm cursor-pointer"><input type="checkbox" checked={t.done} onChange={()=>toggle(t)}/><span className={t.done?'line-through muted':''} title={t.description}>{t.title}</span><span className="ml-auto muted text-xs whitespace-nowrap">{t.module} · due {t.due_date}</span></label></React.Fragment>}):<Empty text="No tasks in your plan yet. Generate a plan to get started."/>}</>},
 performance(){const {run}=useC();const r=useApi('/api/performance');
  const blank={test_date:todayStr(),attempt_type:'Mock',listening:'',reading:'',writing:'',speaking:'',remarks:''};
  const [form,setForm]=useState(null),[editId,setEditId]=useState(null),[err,setErr]=useState('');
  const g=gate(r);if(g)return g;const rows=r.data.results,sm=r.data.summary;
  const vals=form?['listening','reading','writing','speaking'].map(k=>form[k]):[];const okVals=form&&vals.every(v=>v!==''&&!isNaN(v));
  const submit=async e=>{e.preventDefault();setErr('');
   if(!form.test_date)return setErr('Choose the test date.');if(form.test_date>todayStr())return setErr('Test date cannot be in the future.');
   for(const k of ['listening','reading','writing','speaking']){const v=form[k];if(v===''||isNaN(v)||+v<0||+v>9||(+v*2)%1!==0)return setErr('Each band must be between 0 and 9 in steps of 0.5.')}
   const body={test_date:form.test_date,attempt_type:form.attempt_type,listening:+form.listening,reading:+form.reading,writing:+form.writing,speaking:+form.speaking,remarks:form.remarks.trim()||null};
   const ok=await run(()=>api(editId?'/api/performance/'+editId:'/api/performance',{method:editId?'PUT':'POST',body}),editId?'Result updated.':'Result recorded.');
   if(ok){setForm(null);setEditId(null);r.reload()}};
  const del=async x=>{if(!window.confirm('Delete the result from '+x.test_date+'?'))return;await run(()=>api('/api/performance/'+x.id,{method:'DELETE'}),'Result deleted.');r.reload()};
  const chrono=[...rows].reverse();
  return <><Title>My Performance</Title>
   <div className="grid grid-cols-3 gap-3 mb-4"><Stat label="Latest overall" value={sm?fmtBand(sm.latest_overall):'—'}/><Stat label="Best overall" value={sm?fmtBand(sm.best_overall):'—'}/><Stat label="Results recorded" value={sm?sm.attempts:0}/></div>
   <div className="mb-3"><button className="btn" onClick={()=>{setForm({...blank});setEditId(null);setErr('')}}>Record a result</button></div>
   {form&&<form noValidate onSubmit={submit} className="card mb-4 grid sm:grid-cols-4 gap-3">
    <label className="text-sm sm:col-span-2">Test date<input className="inp mt-1" type="date" max={todayStr()} value={form.test_date} onChange={e=>setForm({...form,test_date:e.target.value})}/></label>
    <label className="text-sm sm:col-span-2">Type<select className="inp mt-1" value={form.attempt_type} onChange={e=>setForm({...form,attempt_type:e.target.value})}><option>Mock</option><option>Official</option></select></label>
    {MODS.map(m=><label key={m} className="text-sm">{m} band<input className="inp mt-1" type="number" step="0.5" min="0" max="9" value={form[m.toLowerCase()]} onChange={e=>setForm({...form,[m.toLowerCase()]:e.target.value})}/></label>)}
    <label className="text-sm sm:col-span-4">Feedback or remarks (optional)<input className="inp mt-1" maxLength="500" value={form.remarks} onChange={e=>setForm({...form,remarks:e.target.value})}/></label>
    <div className="sm:col-span-4 text-sm muted">Overall band (calculated): <b className="text-red-600">{okVals?fmtBand(ieltsOverall(vals.map(Number))):'—'}</b></div>
    {err&&<div className="sm:col-span-4 text-red-600 text-sm">{err}</div>}
    <div className="sm:col-span-4 flex gap-2"><button className="btn">Save</button><button type="button" className="btn2" onClick={()=>setForm(null)}>Cancel</button></div></form>}
   {rows.length>1&&<div className="mb-4"><BarChart title="Overall band over time" max={9} data={chrono.map(x=>[x.test_date,x.overall])}/></div>}
   {rows.length?<div className="card overflow-x-auto p-0"><table className="w-full"><thead><tr><th>Date</th><th>Type</th><th>L</th><th>R</th><th>W</th><th>S</th><th>Overall</th><th>Remarks</th><th></th></tr></thead><tbody>
    {rows.map(x=><tr key={x.id}><td>{x.test_date}</td><td>{x.attempt_type}</td><td>{fmtBand(x.listening)}</td><td>{fmtBand(x.reading)}</td><td>{fmtBand(x.writing)}</td><td>{fmtBand(x.speaking)}</td><td><b>{fmtBand(x.overall)}</b></td><td>{x.remarks||''}</td>
     <td className="whitespace-nowrap text-right"><button className="btn2 mr-1" onClick={()=>{setForm({test_date:x.test_date,attempt_type:x.attempt_type,listening:String(x.listening),reading:String(x.reading),writing:String(x.writing),speaking:String(x.speaking),remarks:x.remarks||''});setEditId(x.id);setErr('')}}>Edit</button><button className="btn2" onClick={()=>del(x)}>Delete</button></td></tr>)}</tbody></table></div>:<Empty text="No results recorded yet. Add your first mock test result."/>}</>},
 bookmarks(){const {run}=useC();const r=useApi('/api/bookmarks');const g=gate(r);if(g)return g;
  const rm=async b=>{await run(()=>api('/api/bookmarks/'+b.id,{method:'DELETE'}),'Bookmark removed.');r.reload()};
  return <><Title>My Bookmarks</Title>{r.data.length?r.data.map(b=><div key={b.id} className="card mb-2 flex justify-between items-center text-sm"><span><b>{b.resource.title}</b> <span className="muted">· {b.resource.module}</span></span><span>{b.resource.url&&<a className="btn2 mr-1 inline-block" href={b.resource.url} target="_blank" rel="noopener">Open</a>}<button className="btn2" onClick={()=>rm(b)}>Remove</button></span></div>):<Empty text="You have no bookmarks yet."/>}</>},
 profile:Profile};

/* ---------- teacher pages ---------- */
function StudentPerf(){
 const r=useApi('/api/students');const [open,setOpen]=useState(null);const h=useApi(open?'/api/students/'+open+'/performance':null);const g=gate(r);if(g)return g;
 return <><Title>Student Performance</Title>{r.data.length?r.data.map(s=><div key={s.id} className="card mb-3"><div className="flex justify-between items-center mb-2"><div className="font-medium">{s.name} <span className="muted text-sm">· target {fmtBand(s.target_band)} · latest overall {fmtBand(s.latest_overall)}</span></div><button className="btn2" onClick={()=>setOpen(open===s.id?null:s.id)}>{open===s.id?'Hide history':'View history'}</button></div><ModuleCards scores={s.scores}/>
  {open===s.id&&(h.data?(h.data.results.length?<div className="overflow-x-auto mt-3"><table className="w-full"><thead><tr><th>Date</th><th>Type</th><th>L</th><th>R</th><th>W</th><th>S</th><th>Overall</th><th>Remarks</th></tr></thead><tbody>{h.data.results.map(x=><tr key={x.id}><td>{x.test_date}</td><td>{x.attempt_type}</td><td>{fmtBand(x.listening)}</td><td>{fmtBand(x.reading)}</td><td>{fmtBand(x.writing)}</td><td>{fmtBand(x.speaking)}</td><td><b>{fmtBand(x.overall)}</b></td><td>{x.remarks||''}</td></tr>)}</tbody></table></div>:<div className="muted text-sm mt-3">No results recorded.</div>):<div className="muted text-sm mt-3">Loading…</div>)}</div>):<Empty text="No students yet."/>}</>;
}
const T={
 dashboard(){const r=useApi('/api/staff/dashboard');const g=gate(r);if(g)return g;const d=r.data;return <><Title>Teacher Dashboard</Title><div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-5">
  <Stat label="Total students" value={d.students}/><Stat label="Learning resources" value={d.resources}/><Stat label="Upcoming mock tests" value={d.upcoming_mock_tests}/><Stat label="Booked slots" value={d.booked_seats}/></div>
  <h2 className="font-semibold mb-2">Recent student activity</h2>{d.recent_activity.length?d.recent_activity.map((a,i)=><div key={i} className="card mb-2 text-sm">{a.message} <span className="muted">· {fmtDT(a.at)}</span></div>):<Empty text="No activity yet."/>}</>},
 resources:ResourcesCrud,tests:TestsCrud,mocks:()=><Bookings/>,
 students(){const r=useApi('/api/students');const g=gate(r);if(g)return g;return <><Title>Student List</Title><Crud readOnly items={r.data} onSave={()=>{}} onDelete={()=>{}} cols={[['name','Name'],['email','Email'],['active','Status',u=>u.is_active?'Active':'Inactive']]} fields={[]}/></>},
 performance:StudentPerf,
 profile:Profile};

/* ---------- admin pages ---------- */
function BarChart({title,data,max}){const mx=max||Math.max(1,...data.map(d=>d[1]));return <div className="card"><div className="font-semibold text-sm mb-3">{title}</div>{data.map(([l,v])=><div key={l} className="mb-2 text-xs"><div className="flex justify-between"><span>{l}</span><span>{v}</span></div><Progress v={v/mx*100}/></div>)}</div>}
function SettingsPage(){const {setSite,notify}=useC();const r=useApi('/api/admin/settings');const [f,setF]=useState(null),[err,setErr]=useState({}),[ok,setOk]=useState(false);
 useEffect(()=>{if(r.data)setF({name:r.data.site_name,email:r.data.support_email,reg:r.data.allow_registration})},[r.data]);
 const g=gate(r);if(g||!f)return g||<Loading/>;
 const submit=async e=>{e.preventDefault();const er={};if(!f.name.trim())er.name='Required';if(!/^\S+@\S+\.\S+$/.test(f.email))er.email='Enter a valid email';setErr(er);setOk(false);if(Object.keys(er).length)return;
  try{const d=await api('/api/admin/settings',{method:'PUT',body:{site_name:f.name.trim(),support_email:f.email.trim(),allow_registration:f.reg}});setSite(d);setOk(true);notify('Settings saved.')}catch(ex){notify(ex.message,'err')}};
 return <><Title>Settings</Title><form onSubmit={submit} className="card max-w-md grid gap-3">
  {[['name','Site name'],['email','Support email']].map(([k,l])=><label key={k} className="text-sm">{l}<input className="inp mt-1" value={f[k]} onChange={e=>setF({...f,[k]:e.target.value})}/>{err[k]&&<span className="text-red-600 text-xs">{err[k]}</span>}</label>)}
  <label className="text-sm flex gap-2"><input type="checkbox" checked={f.reg} onChange={e=>setF({...f,reg:e.target.checked})}/>Allow new student registration</label>
  <div><button className="btn">Save settings</button>{ok&&<span className="ml-3 text-sm text-red-600">Saved</span>}</div></form></>}
const A={
 dashboard(){const r=useApi('/api/staff/dashboard');const g=gate(r);if(g)return g;const d=r.data;return <><Title>Admin Dashboard</Title><div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-5">
  <Stat label="Registered students" value={d.students}/><Stat label="Teachers" value={d.teachers}/><Stat label="Learning resources" value={d.resources}/><Stat label="Mock test bookings" value={d.booked_seats}/></div>
  <h2 className="font-semibold mb-2">Recent activity</h2>{d.recent_activity.length?d.recent_activity.map((a,i)=><div key={i} className="card mb-2 text-sm">{a.message} <span className="muted">· {fmtDT(a.at)}</span></div>):<Empty text="No activity yet."/>}</>},
 users:()=><UsersCrud title="User Management"/>,teachers:()=><UsersCrud role="teacher" title="Teacher Management"/>,students:()=><UsersCrud role="student" title="Student Management"/>,
 resources:ResourcesCrud,mocks:()=><Bookings admin/>,
 reports(){const r=useApi('/api/admin/reports');const g=gate(r);if(g)return g;const d=r.data;return <><Title>Reports &amp; Analytics</Title><div className="grid md:grid-cols-2 gap-3">
  <BarChart title="Average band by module (recorded results)" max={9} data={d.avg_band_by_module}/><BarChart title="Resources by module" data={d.resources_by_module}/>
  <BarChart title="Users by role" data={d.users_by_role}/><BarChart title="Upcoming mock seats" data={d.mock_seats}/></div></>},
 settings:SettingsPage};
const PAGES={student:S,teacher:T,admin:A};

/* ---------- auth + layout ---------- */
function Login({onLogin,onRegister,site}){
 const [mode,setMode]=useState('login'),[id,setId]=useState(''),[pw,setPw]=useState(''),[name,setName]=useState(''),[pw2,setPw2]=useState(''),[err,setErr]=useState(''),[busy,setBusy]=useState(false);
 const submit=async e=>{e.preventDefault();setErr('');
  if(mode==='login'){if(!id.trim()||!pw)return setErr('Enter your email or username and password.')}
  else{if(!name.trim())return setErr('Enter your full name.');if(!/^\S+@\S+\.\S+$/.test(id.trim()))return setErr('Enter a valid email address.');
   if(pw.length<8)return setErr('Password must be at least 8 characters.');if(pw!==pw2)return setErr('Passwords do not match.')}
  setBusy(true);try{mode==='login'?await onLogin(id.trim(),pw):await onRegister(name.trim(),id.trim(),pw)}catch(ex){setErr(ex.message)}finally{setBusy(false)}};
 return <div className="min-h-screen flex items-center justify-center p-4"><div className="card w-full max-w-sm">
  <div className="text-center mb-5"><div className="text-2xl font-bold text-red-600">{site.site_name}</div><div className="muted text-sm">{mode==='login'?'Sign in to continue':'Create your student account'}</div></div>
  <form onSubmit={submit} className="grid gap-3">{mode==='register'&&<input className="inp" placeholder="Full name" autoComplete="name" value={name} onChange={e=>setName(e.target.value)}/>}
  <input className="inp" placeholder={mode==='login'?'Email or username':'Email'} autoComplete="username" value={id} onChange={e=>setId(e.target.value)}/>
  <input className="inp" type="password" placeholder="Password" autoComplete={mode==='login'?'current-password':'new-password'} value={pw} onChange={e=>setPw(e.target.value)}/>
  {mode==='register'&&<input className="inp" type="password" placeholder="Confirm password" autoComplete="new-password" value={pw2} onChange={e=>setPw2(e.target.value)}/>}
  {err&&<div className="text-red-600 text-sm">{err}</div>}<button className="btn py-2" disabled={busy}>{busy?'Please wait…':mode==='login'?'Login':'Create account'}</button></form>
  {site.allow_registration&&<div className="text-center text-sm mt-3">{mode==='login'?<>New here? <button className="text-red-600 underline" onClick={()=>{setMode('register');setErr('')}}>Create an account</button></>:<>Already registered? <button className="text-red-600 underline" onClick={()=>{setMode('login');setErr('')}}>Sign in</button></>}</div>}
  <div className="soft rounded p-3 mt-4 text-xs muted">Demo accounts:<br/>student@demo.com / student123<br/>teacher@demo.com / teacher123<br/>admin@demo.com / admin123</div></div></div>;
}
function Shell({user,view,go,logout,site,note,children}){
 const [open,setOpen]=useState(false);
 return <div className="min-h-screen md:flex">
  <div className="md:hidden flex items-center justify-between p-3 border-b line card" style={{borderRadius:0}}><b className="text-red-600">{site.site_name}</b><button className="btn2" onClick={()=>setOpen(!open)}>Menu</button></div>
  <aside className={(open?'block':'hidden')+' md:block md:w-60 shrink-0 p-3 border-r line md:min-h-screen'} style={{background:'var(--surface)'}}>
   <div className="hidden md:block text-xl font-bold text-red-600 px-2 mb-1">{site.site_name}</div><div className="muted text-xs px-2 mb-4 capitalize">{user.role} · {user.name}</div>
   <nav className="grid gap-1">{NAV[user.role].map(([k,l])=><button key={k} className={'nav '+(view===k?'on':'')} onClick={()=>{go(user.role+'-'+k);setOpen(false)}}>{l}</button>)}<button className="nav" onClick={logout}>Logout</button></nav></aside>
  <main className="flex-1 p-4 md:p-6 max-w-5xl w-full">{note&&<div role="status" className={'card mb-3 text-sm '+(note.kind==='err'?'text-red-600':'soft')}>{note.msg}</div>}{children}</main></div>;
}
function App(){
 const [user,setUser]=useState(null),[booting,setBooting]=useState(!!tokenStore.get()),[hash,setHash]=useState(location.hash.slice(1)),[site,setSite]=useState({site_name:'IELTS Odyssey',support_email:'',allow_registration:true}),[note,setNote]=useState(null);
 const timer=useRef(null);
 const notify=(msg,kind='ok')=>{setNote({msg,kind});clearTimeout(timer.current);timer.current=setTimeout(()=>setNote(null),5000)};
 const run=async(fn,okMsg)=>{try{const x=await fn();if(okMsg)notify(okMsg);return x===undefined?true:x}catch(e){notify(e.message,'err');return false}};
 const go=r=>{location.hash=r};
 useEffect(()=>{const h=()=>setHash(location.hash.slice(1));addEventListener('hashchange',h);return()=>removeEventListener('hashchange',h)},[]);
 useEffect(()=>{api('/api/site',{auth:false}).then(setSite).catch(()=>{});
  if(tokenStore.get())api('/api/auth/me').then(setUser).catch(()=>tokenStore.clear()).finally(()=>setBooting(false));
  const exp=()=>{setUser(null);notify('Your session has ended. Please sign in again.','err')};addEventListener('auth-expired',exp);return()=>removeEventListener('auth-expired',exp)},[]);
 const [role,view]=hash.split('-');const valid=user&&role===user.role&&NAV[role].some(n=>n[0]===view);
 useEffect(()=>{if(booting)return;if(!user&&hash!=='login')go('login');else if(user&&!valid)go(user.role+'-dashboard')},[hash,user,booting]);
 const finish=d=>{tokenStore.set(d.access_token);setUser(d.user);go(d.user.role+'-dashboard')};
 const login=async(id,pw)=>finish(await api('/api/auth/login',{method:'POST',auth:false,body:{identifier:id,password:pw}}));
 const register=async(name,email,pw)=>finish(await api('/api/auth/register',{method:'POST',auth:false,body:{name,email,password:pw}}));
 const logout=async()=>{try{await api('/api/auth/logout',{method:'POST'})}catch(e){}tokenStore.clear();setUser(null);go('login')};
 if(booting)return <Loading/>;
 if(!user)return <>{note&&<div role="status" className="card m-4 text-sm text-red-600">{note.msg}</div>}<Login onLogin={login} onRegister={register} site={site}/></>;
 if(!valid)return null;
 const Page=PAGES[role][view];
 return <Ctx.Provider value={{user,setUser,site,setSite,notify,run}}><Shell user={user} view={view} go={go} logout={logout} site={site} note={note}><Page key={role+view}/></Shell></Ctx.Provider>;
}
ReactDOM.createRoot(document.getElementById('root')).render(<App/>);
