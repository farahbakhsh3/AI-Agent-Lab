const API="/api/v1";
let agents=[],selectedTaskId=null,memoryItems=[],activeWorkflowId=null,providerCatalog=[],selectedProvider="groq",freeModelCatalog=[];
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
 $("page-title").textContent=({dashboard:"داشبورد",tasks:"مدیریت وظایف",workflows:"گردش‌کار چندایجنتی",agents:"ایجنت‌ها",memory:"مدیریت حافظه",code:"تولید و بازبینی کد",backups:"نسخه‌های پشتیبان و تغییرات",providers:"مدیریت Providerها"})[name]||"AI Agent Lab";
 $("execution-panel").classList.add("hidden");
 if(name==="memory")loadMemory().catch(e=>notify(e.message));
 if(name==="workflows"&&!activeWorkflowId){$("workflow-prompt").value="";$("workflow-response").value="";}
 if(name==="code"){loadCodeArtifacts().catch(e=>notify(e.message));loadExecutionCapabilities().catch(e=>notify(e.message));}
 if(name==="backups"){loadGitStatus().catch(e=>notify(e.message));loadBackups().catch(e=>notify(e.message));}
 if(name==="providers"){loadFreeModelCatalog().catch(e=>notify(e.message));loadManagedProviders().catch(e=>notify(e.message));}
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
 $("git-diff").textContent=r.diff||"تغییر ثبت‌شده‌ای برای نمایش وجود ندارد.";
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
 if(action==="approve"&&!confirm("این محتوا را بررسی کرده‌ای و تأیید می‌کنی؟"))return;
 if(action==="reject"&&!confirm("این پیش‌نویس را رد می‌کنی؟"))return;
 try{
  await apiRequest(`${API}/code-artifacts/${id}/${action}`,{method:"POST",body:JSON.stringify({confirm:true})});
  notify(`عملیات «${labels[action]}» انجام شد.`);
  await loadCodeArtifacts();await previewArtifact(id);
 }catch(err){notify(err.message);}
}
async function loadExecutionCapabilities(){
 const c=await apiRequest(`${API}/execution/capabilities`);
 $("execution-capability").textContent=c.enabled?"اجرای محدود فعال است.":"اجرای کد غیرفعال است: "+c.reason;
}


/* Sequential manual multi-agent workflows */
function renderWorkflow(workflow){
 activeWorkflowId=workflow.id;
 $("workflow-load-id").value=workflow.id;
 $("workflow-status").textContent=`گردش‌کار #${workflow.id} · وظیفه #${workflow.task_id} · وضعیت: ${workflow.status}`;
 $("workflow-steps").innerHTML=workflow.steps.map(step=>`
  <div class="task-item"><div><h3>${Number(step.sequence)}. ${esc(step.agent_name)}</h3>
   <span class="status ${esc(step.status)}">${esc(statusText(step.status))}</span></div>
   <span>${step.status==="completed"?"پاسخ ثبت شده":step.status==="awaiting_input"?"مرحله جاری":"در صف"}</span></div>`).join("");
 const current=workflow.steps.find(step=>step.status==="awaiting_input");
 $("workflow-prompt").value=current?.prompt||"";
 $("run-workflow-provider").disabled=!current||!providerCatalog.some(p=>p.provider===selectedProvider&&p.configured);
 if(current){$("workflow-response").value="";$("submit-workflow-response").disabled=false;$("submit-workflow-response").textContent=`ثبت پاسخ ${current.agent_name} و رفتن به مرحله بعد`;}
 else{$("submit-workflow-response").disabled=true;$("submit-workflow-response").textContent="گردش‌کار تکمیل شده است";}
}
async function createWorkflow(e){
 e.preventDefault();const button=e.submitter;button.disabled=true;
 try{
  const taskId=Number($("workflow-task-id").value);
  const agentNames=$("workflow-agents").value.split(",").map(x=>x.trim()).filter(Boolean);
  const result=await apiRequest(`${API}/workflows`,{method:"POST",body:JSON.stringify({task_id:taskId,agent_names:agentNames})});
  renderWorkflow(result);notify(`گردش‌کار #${result.id} ایجاد شد. Prompt ایجنت اول آماده است.`);
 }catch(err){notify(err.message);}finally{button.disabled=false;}
}
async function loadWorkflow(){
 const id=Number($("workflow-load-id").value);
 if(!Number.isInteger(id)||id<=0)return notify("شناسه گردش‌کار معتبر نیست.");
 try{const result=await apiRequest(`${API}/workflows/${id}`);renderWorkflow(result);}
 catch(err){notify(err.message);}
}
function renderProviderModels(){
 const provider=providerCatalog.find(p=>p.provider===selectedProvider);
 const modelSelect=$("provider-model");
 modelSelect.innerHTML=provider?provider.models.map(m=>`<option value="${esc(m)}">${esc(m)}</option>`).join(""):"";
 if(provider&&provider.models.includes(provider.default_model))modelSelect.value=provider.default_model;
 $("run-workflow-provider").disabled=!provider||!provider.configured||!$("workflow-prompt").value;
}
async function loadProviderCatalog(){
 try{
  const result=await apiRequest(API+"/providers");
  providerCatalog=result.providers||[];
  const enabled=providerCatalog.filter(p=>p.enabled);
  $("provider-select").innerHTML=providerCatalog.map(p=>`<option value="${esc(p.provider)}">${esc(p.display_name||p.provider)}${p.configured?" · آماده":" · غیرفعال/بدون کلید"}</option>`).join("");
  selectedProvider=providerCatalog.some(p=>p.provider===result.default_provider)?result.default_provider:(enabled[0]?.provider||"groq");
  $("provider-select").value=selectedProvider;
  renderProviderModels();
  const ready=providerCatalog.filter(p=>p.configured).map(p=>p.provider);
  $("provider-status").textContent=ready.length?"Providerهای آماده: "+ready.join("، "):"هیچ Provider فعالی با کلید معتبر پیکربندی نشده است. Manual Cloud Bridge همچنان در دسترس است.";
 }catch(err){
  $("provider-status").textContent="خطا در دریافت فهرست Providerها: "+err.message;
  $("run-workflow-provider").disabled=true;
 }
}
async function runWorkflowWithProvider(){
 const prompt=$("workflow-prompt").value;
 if(!prompt)return notify("Prompt مرحله جاری خالی است.");
 const provider=providerCatalog.find(p=>p.provider===selectedProvider);
 if(!provider||!provider.configured)return notify("Provider انتخاب‌شده فعال یا پیکربندی نشده است.");
 const button=$("run-workflow-provider");button.disabled=true;
 try{
  const result=await apiRequest(API+`/providers/${encodeURIComponent(selectedProvider)}/generate`,{method:"POST",body:JSON.stringify({prompt,model:$("provider-model").value})});
  $("workflow-response").value=result.response;
  notify("پاسخ از "+result.provider+" دریافت شد ("+result.model+"). پاسخ را بررسی و سپس ثبت کن.");
 }catch(err){notify(err.message);}
 finally{button.disabled=!prompt||!provider.configured;}
}
async function submitWorkflowResponse(){
 if(!activeWorkflowId)return notify("ابتدا یک گردش‌کار بارگذاری کن.");
 const response=$("workflow-response").value.trim();
 if(!response)return notify("پاسخ مدل ابری خالی است.");
 const button=$("submit-workflow-response");button.disabled=true;
 try{
  const result=await apiRequest(`${API}/workflows/${activeWorkflowId}/response`,{method:"POST",body:JSON.stringify({response})});
  renderWorkflow(result);
  notify(result.status==="completed"?"تمام مراحل گردش‌کار تکمیل شدند.":"پاسخ ثبت شد؛ Prompt ایجنت بعدی آماده است.");
 }catch(err){notify(err.message);button.disabled=false;}
}


/* Provider configuration and selectable model catalog. */
function resetManagedProviderForm(){
 $("provider-management-form").reset();
 $("managed-provider-original-id").value="";
 $("managed-provider-id").disabled=false;
 $("managed-provider-timeout").value="60";
 $("managed-provider-api-key").value="";
 $("managed-provider-new-model").value="";
 $("managed-provider-preset").value="";
 renderManagedModelOptions([]);
 $("provider-form-title").textContent="افزودن Provider";
 $("save-managed-provider").textContent="ذخیره Provider";
}
function managedProviderPayload(){
 const models=[...document.querySelectorAll("[data-managed-model]:checked")].map(x=>x.value);
 return {
  display_name:$("managed-provider-name").value.trim(),
  enabled:$("managed-provider-original-id").value?$("managed-provider-enabled").value==="true":false,
  protocol:$("managed-provider-protocol").value,
  base_url:$("managed-provider-url").value.trim(),
  model:$("managed-provider-model").value.trim(),
  models,
  timeout_seconds:Number($("managed-provider-timeout").value),
  api_key:$("managed-provider-api-key").value
 };
}
async function loadManagedProviders(){
 const result=await apiRequest(API+"/provider-management");
 const providers=result.providers||[];
 if(!providers.length){$("managed-provider-list").innerHTML='<div class="empty-state">Providerی ثبت نشده است.</div>';return;}
 $("managed-provider-list").innerHTML=providers.map(p=>`
  <article class="artifact-card">
   <div><strong>${esc(p.display_name||p.provider)}</strong><span class="artifact-status">${p.enabled?"فعال":"غیرفعال"} ${result.default_provider===p.provider?" · پیش‌فرض":""}</span></div>
   <small>ID: ${esc(p.provider)} · Protocol: ${esc(p.protocol)} · Model: ${esc(p.model||"—")} · Models: ${(p.models||[]).length} · کلید: ${p.has_api_key?"ثبت‌شده":"ثبت‌نشده"}</small>
   <div class="artifact-actions">
    <button class="task-action" data-provider-edit="${esc(p.provider)}" type="button">ویرایش</button>
    <button class="secondary-button" data-provider-enabled="${esc(p.provider)}" data-enabled="${!p.enabled}" type="button">${p.enabled?"غیرفعال‌سازی":"فعال‌سازی"}</button>
    ${p.enabled&&result.default_provider!==p.provider?`<button class="secondary-button" data-provider-default="${esc(p.provider)}" type="button">انتخاب پیش‌فرض</button>`:""}
    ${!["groq","gemini"].includes(p.provider)?`<button class="danger-button" data-provider-delete="${esc(p.provider)}" type="button">حذف</button>`:""}
   </div>
  </article>`).join("");
}
async function loadFreeModelCatalog(){
 const result=await apiRequest(API+"/provider-management/model-catalog");
 freeModelCatalog=result.providers||[];
 $("managed-provider-preset").innerHTML='<option value="">انتخاب الگو...</option>'+freeModelCatalog.map(p=>'<option value="'+esc(p.provider)+'">'+esc(p.display_name)+'</option>').join("");
}
function renderManagedModelOptions(models,selected=[]){
 const box=$("managed-provider-model-options");
 box.innerHTML=models.length?models.map(m=>'<label class="model-option"><input type="checkbox" data-managed-model value="'+esc(m.id)+'" '+(selected.includes(m.id)?"checked":"")+'><span>'+esc(m.name||m.id)+' <small>'+esc(m.id)+'</small></span></label>').join(""):'<div class="empty-state">مدلی برای انتخاب وجود ندارد.</div>';
 box.querySelectorAll("[data-managed-model]").forEach(input=>input.addEventListener("change",updateManagedDefaultModels));
 updateManagedDefaultModels();
}
function updateManagedDefaultModels(){
 const selected=[...document.querySelectorAll("[data-managed-model]:checked")].map(x=>x.value);
 const current=$("managed-provider-model").value;
 $("managed-provider-model").innerHTML=selected.map(id=>'<option value="'+esc(id)+'">'+esc(id)+'</option>').join("")||'<option value="">ابتدا مدل‌ها را انتخاب کن</option>';
 if(selected.includes(current))$("managed-provider-model").value=current;
}
function addManagedProviderModel(){
 const id=$("managed-provider-new-model").value.trim();
 if(!id)return notify("شناسه مدل را وارد کن.");
 if(id.length>200)return notify("شناسه مدل بیش از حد طولانی است.");
 const selected=[...document.querySelectorAll("[data-managed-model]:checked")].map(x=>x.value);
 const existing=[...document.querySelectorAll("[data-managed-model]")].map(x=>x.value);
 if(existing.includes(id))return notify("این مدل قبلاً در فهرست وجود دارد.");
 const models=existing.map(value=>({id:value,name:value}));
 models.push({id,name:id});
 selected.push(id);
 renderManagedModelOptions(models,selected);
 $("managed-provider-new-model").value="";
}
function applyProviderPreset(id){
 const preset=freeModelCatalog.find(p=>p.provider===id);if(!preset)return;
 $("managed-provider-id").value=preset.provider;
 $("managed-provider-name").value=preset.display_name;
 $("managed-provider-url").value=preset.base_url||"";
 $("managed-provider-protocol").value="openai_chat_completions";
 renderManagedModelOptions(preset.models,preset.models.map(m=>m.id));
 if(preset.models.length)$("managed-provider-model").value=preset.models[0].id;
}
async function saveManagedProvider(e){
 e.preventDefault();const button=$("save-managed-provider");button.disabled=true;
 try{
  const original=$("managed-provider-original-id").value;
  const id=$("managed-provider-id").value.trim();
  const payload=managedProviderPayload();
  if(original){
   if(id!==original)throw new Error("شناسه Provider پس از ایجاد قابل تغییر نیست.");
   await apiRequest(API+`/provider-management/${encodeURIComponent(original)}`,{method:"PUT",body:JSON.stringify(payload)});
  }else{
   await apiRequest(API+`/provider-management?provider_id=${encodeURIComponent(id)}`,{method:"POST",body:JSON.stringify(payload)});
  }
  resetManagedProviderForm();await loadManagedProviders();await loadProviderCatalog();notify("تنظیمات Provider ذخیره شد.");
 }catch(err){notify(err.message);}finally{button.disabled=false;}
}
async function editManagedProvider(id){
 try{
  const result=await apiRequest(API+"/provider-management");
  const p=(result.providers||[]).find(x=>x.provider===id);if(!p)return;
  $("managed-provider-original-id").value=id;$("managed-provider-enabled").value=String(!!p.enabled);$("managed-provider-id").value=id;$("managed-provider-id").disabled=true;
  $("managed-provider-name").value=p.display_name||id;$("managed-provider-protocol").value=p.protocol;
  $("managed-provider-url").value=p.base_url||"";$("managed-provider-model").value=p.model||"";
  $("managed-provider-timeout").value=p.timeout_seconds||60;
  $("managed-provider-api-key").value="";
  const configuredModels=p.models||[];
  const availableModels=configuredModels.length?configuredModels:(providerCatalog.find(x=>x.provider===id)?.models||[]);
  renderManagedModelOptions(availableModels.map(item=>typeof item==="string"?{id:item,name:item}:item),availableModels.map(item=>typeof item==="string"?item:item.id));
  $("managed-provider-model").value=p.model||"";
  $("provider-form-title").textContent="ویرایش "+(p.display_name||id);$("save-managed-provider").textContent="ذخیره تغییرات";
  $("provider-management-form").scrollIntoView({behavior:"smooth",block:"start"});
 }catch(err){notify(err.message);}
}
async function setManagedProviderEnabled(id,enabled){
 try{await apiRequest(API+`/provider-management/${encodeURIComponent(id)}/enabled`,{method:"PATCH",body:JSON.stringify({enabled})});await loadManagedProviders();await loadProviderCatalog();notify("وضعیت Provider تغییر کرد.");}
 catch(err){notify(err.message);}
}
async function setManagedProviderDefault(id){
 try{await apiRequest(API+`/provider-management/default/${encodeURIComponent(id)}`,{method:"PUT"});await loadManagedProviders();await loadProviderCatalog();notify("Provider پیش‌فرض تغییر کرد.");}
 catch(err){notify(err.message);}
}
async function deleteManagedProvider(id){
 if(!confirm(`Provider «${id}» حذف شود؟ این عملیات قابل بازگشت نیست.`))return;
 try{await apiRequest(API+`/provider-management/${encodeURIComponent(id)}`,{method:"DELETE"});await loadManagedProviders();await loadProviderCatalog();notify("Provider حذف شد.");}
 catch(err){notify(err.message);}
}

/* Event handlers */
$("task-form").addEventListener("submit",createTask);
$("workflow-form").addEventListener("submit",createWorkflow);
$("load-workflow").addEventListener("click",loadWorkflow);
$("submit-workflow-response").addEventListener("click",submitWorkflowResponse);
$("run-workflow-provider").addEventListener("click",runWorkflowWithProvider);
$("provider-select").addEventListener("change",()=>{selectedProvider=$("provider-select").value;renderProviderModels();});
$("copy-workflow-prompt").addEventListener("click",async()=>{const p=$("workflow-prompt").value;if(!p)return notify("Prompt خالی است.");try{await navigator.clipboard.writeText(p);notify("Prompt کپی شد.");}catch{notify("امکان کپی خودکار وجود ندارد.");}});
$("artifact-form").addEventListener("submit",createArtifact);
$("import-task-artifacts").addEventListener("click",importTaskArtifacts);
$("refresh-artifacts").addEventListener("click",()=>loadCodeArtifacts().then(()=>notify("فهرست بروزرسانی شد.")).catch(e=>notify(e.message)));
$("memory-form").addEventListener("submit",saveMemory);
$("provider-management-form").addEventListener("submit",saveManagedProvider);
$("managed-provider-preset").addEventListener("change",e=>applyProviderPreset(e.target.value));
$("add-managed-provider-model").addEventListener("click",addManagedProviderModel);
$("reset-managed-provider").addEventListener("click",resetManagedProviderForm);
$("refresh-managed-providers").addEventListener("click",()=>loadManagedProviders().catch(e=>notify(e.message)));
$("refresh-git").addEventListener("click",()=>loadGitStatus().catch(e=>notify(e.message)));
$("load-git-diff").addEventListener("click",()=>showGitDiff().catch(e=>notify(e.message)));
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
 const as=e.target.closest("[data-artifact-save]");if(as){changeArtifactState(Number(as.dataset.artifactSave),"save");return;}
 const pe=e.target.closest("[data-provider-edit]");if(pe){editManagedProvider(pe.dataset.providerEdit);return;}
 const pen=e.target.closest("[data-provider-enabled]");if(pen){setManagedProviderEnabled(pen.dataset.providerEnabled,pen.dataset.enabled==="true");return;}
 const pd=e.target.closest("[data-provider-default]");if(pd){setManagedProviderDefault(pd.dataset.providerDefault);return;}
 const pdel=e.target.closest("[data-provider-delete]");if(pdel)deleteManagedProvider(pdel.dataset.providerDelete);
});
async function initialize(){
 updateMemoryScopeFields();
 try{await loadAgents();await loadTasks();notify("اتصال به سرور برقرار شد.");}
 catch(e){notify(e.message);}
}
initialize();

loadProviderCatalog();
