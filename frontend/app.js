const API="/api/v1";
let agents=[],selectedTaskId=null,memoryItems=[];
const $=id=>document.getElementById(id);

async function apiRequest(url,options={}){
 const response=await fetch(url,{...options,headers:{"Content-Type":"application/json",...options.headers}});
 const data=await response.json().catch(()=>({}));
 if(!response.ok){
  const detail=Array.isArray(data.detail)?data.detail.map(x=>x.msg||JSON.stringify(x)).join("، "):data.detail;
  throw new Error(detail||data.message||`خطای سرور: ${response.status}`);
 }
 return data;
}
function notify(message){
 const el=$("notification");el.textContent=message;el.classList.remove("hidden");
 clearTimeout(notify.timer);notify.timer=setTimeout(()=>el.classList.add("hidden"),3500);
}
function esc(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function statusText(s){return ({pending:"در انتظار اجرا",running:"در حال اجرا",awaiting_input:"در انتظار پاسخ",completed:"تکمیل‌شده",failed:"ناموفق"})[s]||s;}
function dateText(v){if(!v)return "—";const d=new Date(v);return isNaN(d)?esc(v):new Intl.DateTimeFormat("fa-IR",{dateStyle:"short",timeStyle:"short"}).format(d);}
function scopeText(s){return ({global:"عمومی",project:"پروژه",agent:"ایجنت"})[s]||s;}

async function loadAgents(){
 agents=await apiRequest(`${API}/agents`);
 $("agent-select").innerHTML=agents.map(a=>`<option value="${esc(a.name||"")}">${esc(a.name||"")} - ${esc(a.role||"")}</option>`).join("");
 $("total-agents").textContent=agents.length;
 $("agents-list").innerHTML=agents.map(a=>`<div class="agent-card"><h3>${esc(a.name)}</h3><p>${esc(a.role)}</p><p>${esc(a.description)}</p></div>`).join("")||'<div class="empty-state">ایجنتی ثبت نشده است.</div>';
}
async function loadTasks(){
 const tasks=await apiRequest(`${API}/tasks`);
 $("total-tasks").textContent=tasks.length;
 $("completed-tasks").textContent=tasks.filter(t=>t.status==="completed").length;
 $("waiting-tasks").textContent=tasks.filter(t=>t.status==="awaiting_input").length;
 const html=tasks.map(t=>`<div class="task-item"><div><h3>${esc(t.title)}</h3><p>شناسه: ${Number(t.id)}</p><span class="status ${esc(t.status)}">${esc(statusText(t.status))}</span></div><button class="task-action" data-task-id="${Number(t.id)}" type="button">مشاهده</button></div>`).join("");
 $("recent-tasks").innerHTML=html||"هنوز وظیفه‌ای ثبت نشده است.";
 $("all-tasks").innerHTML=html||"هنوز وظیفه‌ای ثبت نشده است.";
}
async function createTask(e){
 e.preventDefault();const b=e.submitter;b.disabled=true;
 try{
  const r=await apiRequest(`${API}/tasks`,{method:"POST",body:JSON.stringify({title:$("task-title").value.trim(),description:$("task-description").value.trim(),agent_name:$("agent-select").value})});
  $("task-form").reset();notify("وظیفه با موفقیت ایجاد شد.");await openTask(r.task_id);await loadTasks();
 }catch(err){notify(err.message);}finally{b.disabled=false;}
}
async function openTask(id){
 const t=await apiRequest(`${API}/tasks/${id}`);selectedTaskId=t.id;
 $("execution-info").innerHTML=`<p>شناسه وظیفه: ${Number(t.id)}</p><p>عنوان: ${esc(t.title)}</p><p>وضعیت: ${esc(statusText(t.status))}</p>`;
 $("prompt-output").value=t.prompt||"";$("response-input").value=t.result||"";
 $("submit-response").disabled=t.status!=="awaiting_input";
 $("submit-response").textContent=t.status==="awaiting_input"?"ثبت پاسخ و تکمیل وظیفه":"این وظیفه در انتظار پاسخ نیست";
 $("execution-panel").classList.remove("hidden");$("execution-panel").scrollIntoView({behavior:"smooth",block:"start"});
}
async function submitResponse(){
 if(!selectedTaskId)return notify("ابتدا یک وظیفه انتخاب کن.");
 const response=$("response-input").value.trim();if(!response)return notify("پاسخ ChatGPT خالی است.");
 const b=$("submit-response");b.disabled=true;
 try{await apiRequest(`${API}/tasks/${selectedTaskId}/response`,{method:"POST",body:JSON.stringify({response})});notify("پاسخ ذخیره شد و وظیفه تکمیل شد.");await loadTasks();await openTask(selectedTaskId);}
 catch(e){notify(e.message);}finally{b.disabled=false;}
}
function showSection(name){
 document.querySelectorAll(".section").forEach(s=>s.classList.add("hidden"));
 $(`${name}-section`).classList.remove("hidden");
 document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.section===name));
 $("page-title").textContent=({dashboard:"داشبورد",tasks:"مدیریت وظایف",agents:"ایجنت‌ها",memory:"مدیریت حافظه",code:"تولید و بازبینی کد",backups:"نسخه‌های پشتیبان و تغییرات"})[name]||"AI Agent Lab";
 $("execution-panel").classList.add("hidden");
 if(name==="memory")loadMemory().catch(e=>notify(e.message));
 if(name==="code"){loadCodeArtifacts().catch(e=>notify(e.message));loadExecutionCapabilities().catch(e=>notify(e.message));}
 if(name==="backups"){loadGitStatus().catch(e=>notify(e.message));loadBackups().catch(e=>notify(e.message));}
}

/* Memory management */
function updateMemoryScopeFields(){
 const scope=$("memory-scope").value;
 $("memory-agent-field").classList.toggle("hidden",scope!=="agent");
 $("memory-project-field").classList.toggle("hidden",scope!=="project");
 $("memory-agent-name").required=scope==="agent";
 $("memory-project-id").required=scope==="project";
}
function resetMemoryForm(){
 $("memory-form").reset();$("memory-id").value="";$("memory-scope").disabled=false;
 $("memory-form-heading").textContent="افزودن حافظه جدید";$("save-memory").textContent="ثبت حافظه";
 $("cancel-memory-edit").classList.add("hidden");updateMemoryScopeFields();
}
function createMemoryPayload(){
 const scope=$("memory-scope").value;
 const p={scope,title:$("memory-title").value.trim(),content:$("memory-content").value.trim(),tags:$("memory-tags").value.trim()};
 if(scope==="agent")p.agent_name=$("memory-agent-name").value.trim();
 if(scope==="project"){
  const id=Number($("memory-project-id").value);
  if(!Number.isInteger(id)||id<=0)throw new Error("شناسه پروژه باید عدد صحیح مثبت باشد.");
  p.project_id=id;
 }
 return p;
}
async function saveMemory(e){
 e.preventDefault();const b=$("save-memory");b.disabled=true;
 try{
  const id=$("memory-id").value;
  const payload=id?{title:$("memory-title").value.trim(),content:$("memory-content").value.trim(),tags:$("memory-tags").value.trim()}:createMemoryPayload();
  if(!payload.title||!payload.content)throw new Error("عنوان و محتوای حافظه الزامی هستند.");
  if(id){await apiRequest(`${API}/memory/${Number(id)}`,{method:"PUT",body:JSON.stringify(payload)});notify("حافظه با موفقیت ویرایش شد.");}
  else{await apiRequest(`${API}/memory`,{method:"POST",body:JSON.stringify(payload)});notify("حافظه با موفقیت ثبت شد.");}
  resetMemoryForm();await loadMemory();
 }catch(err){notify(err.message);}finally{b.disabled=false;}
}
function editMemory(id){
 const m=memoryItems.find(x=>x.id===id);if(!m)return notify("حافظه موردنظر پیدا نشد.");
 $("memory-id").value=m.id;$("memory-scope").value=m.scope;$("memory-scope").disabled=true;
 $("memory-title").value=m.title||"";$("memory-content").value=m.content||"";$("memory-tags").value=m.tags||"";
 $("memory-agent-name").value=m.agent_name||"";$("memory-project-id").value=m.project_id??"";
 updateMemoryScopeFields();$("memory-form-heading").textContent=`ویرایش حافظه شماره ${m.id}`;
 $("save-memory").textContent="ذخیره تغییرات";$("cancel-memory-edit").classList.remove("hidden");
 $("memory-form").scrollIntoView({behavior:"smooth",block:"start"});
}
async function deleteMemory(id){
 const m=memoryItems.find(x=>x.id===id);if(!m)return;
 if(!confirm(`حافظه «${m.title}» با شناسه ${id} حذف شود؟ این عملیات قابل بازگشت نیست.`))return;
 try{
  await apiRequest(`${API}/memory/${id}`,{method:"DELETE"});notify("حافظه حذف شد.");
  if(Number($("memory-id").value)===id)resetMemoryForm();await loadMemory();
 }catch(e){notify(e.message);}
}
function renderMemory(items){
 if(!items.length){$("memory-list").innerHTML='<div class="empty-state">حافظه‌ای مطابق فیلترهای انتخاب‌شده پیدا نشد.</div>';return;}
 $("memory-list").innerHTML=items.map(m=>`
  <article class="memory-card">
   <div class="memory-card-top"><div class="memory-heading"><h3>${esc(m.title)}</h3><span class="memory-scope scope-${esc(m.scope)}">${esc(scopeText(m.scope))}</span></div><span class="memory-id">شناسه: ${Number(m.id)}</span></div>
   <p class="memory-content">${esc(m.content)}</p>
   <div class="memory-meta">
    ${m.agent_name?`<span>ایجنت: ${esc(m.agent_name)}</span>`:""}
    ${m.project_id!=null?`<span>پروژه: ${Number(m.project_id)}</span>`:""}
    ${m.tags?`<span>برچسب‌ها: ${esc(m.tags)}</span>`:""}
    <span>آخرین تغییر: ${esc(dateText(m.updated_at))}</span>
   </div>
   <div class="memory-actions"><button class="task-action" data-memory-edit="${Number(m.id)}" type="button">ویرایش</button><button class="danger-button" data-memory-delete="${Number(m.id)}" type="button">حذف</button></div>
  </article>`).join("");
}
async function loadMemory(){
 const p=new URLSearchParams(),scope=$("memory-filter-scope").value,q=$("memory-search").value.trim();
 if(scope)p.set("scope",scope);if(q)p.set("q",q);p.set("limit","100");
 $("memory-list").innerHTML='<div class="empty-state">در حال دریافت حافظه‌ها...</div>';
 const suffix=p.toString(),items=await apiRequest(`${API}/memory${suffix?`?${suffix}`:""}`);
 if(!Array.isArray(items))throw new Error("ساختار پاسخ API حافظه معتبر نیست؛ انتظار آرایه داشتیم.");
 memoryItems=items;
 $("memory-total").textContent=items.length;
 $("memory-global-total").textContent=items.filter(x=>x.scope==="global").length;
 $("memory-project-total").textContent=items.filter(x=>x.scope==="project").length;
 $("memory-agent-total").textContent=items.filter(x=>x.scope==="agent").length;
 renderMemory(items);
}



/* Workspace backups and read-only Git inspection */
async function loadGitStatus(){
 const s=await apiRequest(`${API}/git/status`);
 $("git-status").textContent=`شاخه: ${s.branch||"—"} | تغییرات Workspace: ${s.count}`+
  (s.workspace_changes.length?" | "+s.workspace_changes.map(x=>`${x.index_status}${x.worktree_status} ${x.path}`).join("، "):" | تغییری ثبت نشده است");
}
async function showGitDiff(){
 const p=$("git-diff-path").value.trim(),q=p?`?path=${encodeURIComponent(p)}`:"";
 const r=await apiRequest(`${API}/git/diff${q}`);
 $("git-diff-output").textContent=r.diff||"تغییر ثبت‌شده‌ای برای نمایش وجود ندارد.";
 if(r.truncated)notify("Diff به سقف ۲۰۰ کیلوبایت محدود شد.");
}
async function createBackup(){
 const path=$("backup-path").value.trim();
 if(!path)return notify("مسیر فایل را وارد کن.");
 const reason=$("backup-reason").value.trim()||"manual";
 const b=$("create-backup");b.disabled=true;
 try{
  const r=await apiRequest(`${API}/backups`,{method:"POST",body:JSON.stringify({relative_path:path,reason})});
  notify(`Snapshot شماره ${r.id} ایجاد شد.`);await loadBackups();
 }catch(e){notify(e.message);}finally{b.disabled=false;}
}
async function loadBackups(){
 const items=await apiRequest(`${API}/backups`);
 if(!items.length){$("backup-list").innerHTML='<div class="empty-state">نسخه پشتیبانی ثبت نشده است.</div>';return;}
 $("backup-list").innerHTML=items.map(x=>`
  <article class="artifact-card">
   <div><strong>${esc(x.relative_path)}</strong><span class="artifact-status">#${Number(x.id)}</span></div>
   <small>${esc(dateText(x.created_at))} · ${Number(x.size)} بایت · SHA256 ${esc(x.sha256.slice(0,12))}… · ${esc(x.reason)}</small>
   <div class="artifact-actions"><button class="primary-button" data-backup-restore="${Number(x.id)}" type="button">بازگردانی این نسخه</button></div>
  </article>`).join("");
}
async function restoreBackup(id){
 if(!confirm("این نسخه جایگزین محتوای فعلی فایل می‌شود. قبل از بازگردانی، نسخه فعلی به‌صورت خودکار Snapshot می‌شود. ادامه می‌دهی؟"))return;
 try{
  const r=await apiRequest(`${API}/backups/${id}/restore`,{method:"POST",body:JSON.stringify({confirm:true})});
  notify(`بازگردانی انجام شد. نسخه ایمنی فعلی: #${r.safety_snapshot.id}`);
  await loadBackups();await loadGitStatus();
 }catch(e){notify(e.message);}
}

/* Code artifact review and approval */
async function createArtifact(e){
 e.preventDefault();
 const button=$("create-artifact");button.disabled=true;
 try{
  const payload={
   relative_path:$("artifact-path").value.trim(),
   language:$("artifact-language").value.trim(),
   content:$("artifact-content").value
  };
  const item=await apiRequest(`${API}/code-artifacts`,{method:"POST",body:JSON.stringify(payload)});
  $("artifact-form").reset();$("artifact-language").value="python";
  notify(`پیش‌نویس شماره ${item.id} ثبت شد؛ هنوز در Workspace ذخیره نشده است.`);
  await loadCodeArtifacts();await previewArtifact(item.id);
 }catch(err){notify(err.message);}finally{button.disabled=false;}
}

async function importTaskArtifacts(){
 const taskId=Number($("artifact-task-id").value);
 if(!Number.isInteger(taskId)||taskId<=0)return notify("شناسه وظیفه معتبر نیست.");
 const button=$("import-task-artifacts");button.disabled=true;
 try{
  const result=await apiRequest(`${API}/code-artifacts/import-task/${taskId}`,{method:"POST"});
  notify(`${result.count} فایل به‌صورت پیش‌نویس وارد شد؛ هیچ فایلی هنوز ذخیره نشده است.`);
  await loadCodeArtifacts();
  if(result.artifacts.length)await previewArtifact(result.artifacts[0].id);
 }catch(err){notify(err.message);}finally{button.disabled=false;}
}

async function loadCodeArtifacts(){
 const items=await apiRequest(`${API}/code-artifacts`);
 if(!items.length){$("artifact-list").innerHTML='<div class="empty-state">هنوز پیش‌نویسی ثبت نشده است.</div>';return;}
 $("artifact-list").innerHTML=items.map(item=>`
  <article class="artifact-card">
   <div><strong>${esc(item.relative_path)}</strong><span class="artifact-status status-${esc(item.status)}">${esc(item.status)}</span></div>
   <small>شناسه: ${Number(item.id)} · زبان: ${esc(item.language)} · SHA256: ${esc(item.sha256.slice(0,12))}…</small>
   <div class="artifact-actions">
    <button class="task-action" data-artifact-preview="${Number(item.id)}" type="button">بازبینی</button>
    ${item.status==="draft"?`<button class="primary-button" data-artifact-approve="${Number(item.id)}" type="button">تأیید</button><button class="danger-button" data-artifact-reject="${Number(item.id)}" type="button">رد</button>`:""}
    ${item.status==="approved"?`<button class="primary-button" data-artifact-save="${Number(item.id)}" type="button">ذخیره در Workspace</button><button class="danger-button" data-artifact-reject="${Number(item.id)}" type="button">رد</button>`:""}
   </div>
  </article>`).join("");
}
async function previewArtifact(id){
 const item=await apiRequest(`${API}/code-artifacts/${id}`);
 $("artifact-preview-meta").textContent=`#${item.id} · ${item.relative_path} · ${item.status} · SHA256 ${item.sha256}`;
 $("artifact-preview").textContent=item.content;
}
async function changeArtifactState(id,action){
 const labels={approve:"تأیید",reject:"رد",save:"ذخیره"};
 if(action==="save"&&!confirm("فایل تأییدشده در Workspace ایجاد شود؟ فایل موجود بازنویسی نخواهد شد."))return;
 if(action==="approve"&&!confirm("این محتوا را بررسی کرده‌ای و ذخیره آن در Workspace را تأیید می‌کنی؟"))return;
 try{
  await apiRequest(`${API}/code-artifacts/${id}/${action}`,{method:"POST"});
  notify(`عملیات «${labels[action]}» انجام شد.`);
  await loadCodeArtifacts();await previewArtifact(id);
 }catch(err){notify(err.message);}
}
async function loadExecutionCapabilities(){
 const c=await apiRequest(`${API}/execution/capabilities`);
 $("execution-capability").textContent=c.enabled?"اجرای محدود فعال است.":"اجرای کد غیرفعال است: "+c.reason;
}

/* Event handlers */
$("task-form").addEventListener("submit",createTask);
$("artifact-form").addEventListener("submit",createArtifact);
$("import-task-artifacts").addEventListener("click",importTaskArtifacts);
$("refresh-artifacts").addEventListener("click",()=>loadCodeArtifacts().then(()=>notify("فهرست بروزرسانی شد.")).catch(e=>notify(e.message)));
$("memory-form").addEventListener("submit",saveMemory);
$("refresh-git").addEventListener("click",()=>loadGitStatus().catch(e=>notify(e.message)));
$("show-git-diff").addEventListener("click",()=>showGitDiff().catch(e=>notify(e.message)));
$("create-backup").addEventListener("click",createBackup);
$("refresh-backups").addEventListener("click",()=>loadBackups().catch(e=>notify(e.message)));
$("memory-scope").addEventListener("change",updateMemoryScopeFields);
$("reset-memory-form").addEventListener("click",resetMemoryForm);
$("cancel-memory-edit").addEventListener("click",resetMemoryForm);
$("refresh-memory").addEventListener("click",()=>loadMemory().then(()=>notify("فهرست حافظه بروزرسانی شد.")).catch(e=>notify(e.message)));
$("memory-filter-form").addEventListener("submit",e=>{e.preventDefault();loadMemory().catch(err=>notify(err.message));});
$("clear-memory-filters").addEventListener("click",()=>{$("memory-filter-scope").value="";$("memory-search").value="";loadMemory().catch(e=>notify(e.message));});
$("submit-response").addEventListener("click",submitResponse);
$("copy-prompt").addEventListener("click",async()=>{
 const p=$("prompt-output").value;if(!p)return notify("Prompt خالی است.");
 try{await navigator.clipboard.writeText(p);notify("Prompt کپی شد.");}catch{notify("امکان کپی خودکار وجود ندارد.");}
});
$("close-execution").addEventListener("click",()=>{$("execution-panel").classList.add("hidden");selectedTaskId=null;});
$("refresh-dashboard").addEventListener("click",async()=>{try{await loadAgents();await loadTasks();notify("اطلاعات بروزرسانی شد.");}catch(e){notify(e.message);}});
$("refresh-tasks").addEventListener("click",()=>loadTasks().then(()=>notify("وظایف بروزرسانی شدند.")).catch(e=>notify(e.message)));
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>showSection(b.dataset.section)));
document.addEventListener("click",e=>{
 const task=e.target.closest("[data-task-id]");if(task){openTask(Number(task.dataset.taskId)).catch(err=>notify(err.message));return;}
 const edit=e.target.closest("[data-memory-edit]");if(edit){editMemory(Number(edit.dataset.memoryEdit));return;}
 const del=e.target.closest("[data-memory-delete]");if(del){deleteMemory(Number(del.dataset.memoryDelete));return;}
 const br=e.target.closest("[data-backup-restore]");if(br){restoreBackup(Number(br.dataset.backupRestore));return;}
 const ap=e.target.closest("[data-artifact-preview]");if(ap){previewArtifact(Number(ap.dataset.artifactPreview)).catch(err=>notify(err.message));return;}
 const aa=e.target.closest("[data-artifact-approve]");if(aa){changeArtifactState(Number(aa.dataset.artifactApprove),"approve");return;}
 const ar=e.target.closest("[data-artifact-reject]");if(ar){changeArtifactState(Number(ar.dataset.artifactReject),"reject");return;}
 const as=e.target.closest("[data-artifact-save]");if(as)changeArtifactState(Number(as.dataset.artifactSave),"save");
});
async function initialize(){
 updateMemoryScopeFields();
 try{await loadAgents();await loadTasks();notify("اتصال به سرور برقرار شد.");}
 catch(e){notify(e.message);}
}
initialize();


/* Workspace snapshots and read-only Git inspection */
async function loadBackups(){
 const items=await apiRequest(`${API}/backups`);
 $("backup-list").innerHTML=items.length?items.map(x=>`
  <article class="artifact-card">
   <div><strong>${esc(x.relative_path)}</strong><span class="artifact-status">${esc(x.reason)}</span></div>
   <small>ID ${Number(x.id)} · ${Number(x.size)} bytes · SHA256 ${esc(x.sha256)} · ${esc(dateText(x.created_at))}</small>
   <div class="artifact-actions"><button class="danger-button" data-restore-backup="${Number(x.id)}" type="button">بازگردانی این نسخه</button></div>
  </article>`).join(""):'<div class="empty-state">هنوز Snapshotای ثبت نشده است.</div>';
}
async function createBackup(){
 const path=$("backup-path").value.trim();if(!path)return notify("مسیر فایل را وارد کن.");
 const button=$("create-backup");button.disabled=true;
 try{
  const item=await apiRequest(`${API}/backups`,{method:"POST",body:JSON.stringify({relative_path:path,reason:$("backup-reason").value.trim()||"manual"})});
  notify(`Snapshot شماره ${item.id} ایجاد شد.`);await loadBackups();
 }catch(err){notify(err.message);}finally{button.disabled=false;}
}
async function restoreBackup(id){
 if(!confirm("بازگردانی، محتوای فعلی فایل را جایگزین می‌کند. پیش از آن Snapshot ایمنی از نسخه فعلی گرفته می‌شود. ادامه می‌دهی؟"))return;
 try{
  const result=await apiRequest(`${API}/backups/${id}/restore`,{method:"POST",body:JSON.stringify({confirm:true})});
  notify(`بازگردانی انجام شد. Snapshot ایمنی: ${result.safety_snapshot?.id??"ایجاد نشد"}`);await loadBackups();
 }catch(err){notify(err.message);}
}
async function loadGitStatus(){
 const result=await apiRequest(`${API}/git/status`);
 $("git-status").textContent=`Branch: ${result.branch||"(detached)"}\nWorkspace changes: ${result.count}\n`+result.workspace_changes.map(x=>`${x.index_status}${x.worktree_status} ${x.path}`).join("\n");
}
async function loadGitDiff(){
 const path=$("git-diff-path").value.trim();
 const url=path?`${API}/git/diff?path=${encodeURIComponent(path)}`:`${API}/git/diff`;
 const result=await apiRequest(url);
 $("git-diff").textContent=result.diff||"تغییر قابل نمایش وجود ندارد.";
 if(result.truncated)notify("Diff در ۲۰۰ کیلوبایت محدود شد.");
}
document.querySelectorAll(".nav-item").forEach(button=>button.addEventListener("click",()=>{
 if(button.dataset.section==="backups"){
  loadBackups().catch(err=>notify(err.message));
  loadGitStatus().catch(err=>notify(err.message));
 }
}));
$("create-backup").addEventListener("click",createBackup);
$("refresh-backups").addEventListener("click",()=>loadBackups().catch(err=>notify(err.message)));
$("refresh-git").addEventListener("click",()=>loadGitStatus().catch(err=>notify(err.message)));
$("load-git-diff").addEventListener("click",()=>loadGitDiff().catch(err=>notify(err.message)));
document.addEventListener("click",event=>{
 const button=event.target.closest("[data-restore-backup]");
 if(button)restoreBackup(Number(button.dataset.restoreBackup));
});
