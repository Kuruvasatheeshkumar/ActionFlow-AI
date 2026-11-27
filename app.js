let activePlanId = null, currentGoal = '', taskData = [];
const $ = (id) => document.getElementById(id);
const modal = $('modal');
function openModal(){ modal.classList.remove('hidden'); $('goal').focus(); }
function closeModal(){ modal.classList.add('hidden'); }
$('start-planning').onclick = openModal; $('empty-create').onclick = openModal; $('nav-planner').onclick = openModal; $('close-modal').onclick = closeModal;
modal.addEventListener('click', e => { if(e.target === modal) closeModal(); });
function showToast(text){ const toast=document.createElement('div'); toast.className='toast'; toast.textContent=text; document.body.appendChild(toast); setTimeout(()=>toast.remove(),3000); }
function renderTasks(tasks){ taskData=tasks||[]; const list=$('task-list'); list.innerHTML='';
  if(!tasks.length){ list.innerHTML='<div class="empty-mini">No tasks to display.</div>'; return; }
  let currentDay=null;
  tasks.forEach(task=>{
    if(currentDay!==task.day){currentDay=task.day; const label=document.createElement('div');label.className='day-label';label.innerHTML=`<span>DAY ${task.day}</span><span class="day-line"></span>`;list.appendChild(label);}
    const item=document.createElement('div');item.className='task-item'+(task.completed?' completed':'');
    item.innerHTML=`<label class="task-check"><input type="checkbox" ${task.completed?'checked':''}><span class="checkmark"></span></label><div class="task-content"><b>${esc(task.title)}</b><p>${esc(task.description||'')}</p></div><span class="priority ${String(task.priority||'medium').toLowerCase()}">${esc(task.priority||'Medium')}</span>`;
    item.querySelector('input').addEventListener('change',async e=>{await fetch('/api/tasks/'+task.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({completed:e.target.checked})});task.completed=e.target.checked?1:0;item.classList.toggle('completed',e.target.checked);updateStats();});list.appendChild(item);
  }); updateStats();
}
function updateStats(){const total=taskData.length,done=taskData.filter(t=>t.completed).length; $('total-count').textContent=total;$('done-count').textContent=done;$('remaining-count').textContent=total-done;$('progress-percent').textContent=total?Math.round(done/total*100)+'%':'0%';}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
$('goal-form').addEventListener('submit',async e=>{e.preventDefault();const goal=$('goal').value.trim();if(!goal)return; $('loading').classList.remove('hidden'); $('goal-form').classList.add('hidden');try{const res=await fetch('/api/plans',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({goal,deadline:$('deadline').value,hours:$('hours').value})});const data=await res.json();if(!res.ok)throw new Error(data.error||'Unable to create plan');activePlanId=data.id;currentGoal=data.goal;closeModal();$('goal-form').classList.remove('hidden');$('loading').classList.add('hidden');$('empty-state').classList.add('hidden');$('plan-info').classList.remove('hidden');$('plan-info').innerHTML=`<div class="goal-banner"><div><small>ACTIVE GOAL</small><b>${esc(data.goal)}</b><p>${esc(data.summary||'Your personalized roadmap is ready.')}</p></div><span class="goal-star">✦</span></div>`;$('replan-btn').disabled=false;renderTasks(data.tasks);showToast('Your roadmap is ready!');}catch(err){$('goal-form').classList.remove('hidden');$('loading').classList.add('hidden');showToast(err.message);}});
$('replan-btn').onclick=async()=>{if(!activePlanId)return;const btn=$('replan-btn');btn.disabled=true;btn.textContent='↻ Updating...';try{const r=await fetch(`/api/plans/${activePlanId}/replan`,{method:'POST'});const d=await r.json();renderTasks(d.tasks);showToast(d.summary||'Plan refreshed');}catch(e){showToast('Could not replan right now');}btn.disabled=false;btn.textContent='↻ Replan';};
function addMessage(text,who){const div=document.createElement('div');div.className='message '+who;div.textContent=text;$('chat-messages').appendChild(div);$('chat-messages').scrollTop=$('chat-messages').scrollHeight;return div;}
async function sendChat(text){if(!text.trim())return;addMessage(text,'user');$('chat-input').value='';const wait=addMessage('Thinking...','bot');try{const r=await fetch('/api/assistant',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text,goal:currentGoal})});const d=await r.json();wait.textContent=d.reply||'I could not generate a response.';}catch{wait.textContent='Sorry, I could not connect. Please try again.';}}
$('chat-form').addEventListener('submit',e=>{e.preventDefault();sendChat($('chat-input').value);});document.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>sendChat(b.dataset.prompt));
