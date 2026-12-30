let memberData=[],memberQuery='',memberRole='',memberState='',memberNote='',reportData=null
async function adminData(endpoint){
 const r=await fetch('/admin/'+endpoint)
 if(!r.ok||r.redirected){location.replace('/');throw Error('Session ended')}
 return r.json()
}
async function loadMembers(){
 memberData=await adminData('members')
 if(page===2)drawMembers()
}
function memberPanel(){
 return `<div class="toolbar directoryTools">
 <label>${icon('search')}<input aria-label="Search members" placeholder="Name, ID or department" value="${safe(memberQuery)}" oninput="memberQuery=this.value;drawMembers()"></label>
 ${['Role','Status'].map((key,i)=>`<select aria-label="${key}" onchange="${i?'memberState':'memberRole'}=this.value;drawMembers()"><option value="">All ${i?'statuses':'roles'}</option>${(i?['Active','Blocked']:['Student','Faculty']).map(x=>`<option ${x===(i?memberState:memberRole)?'selected':''}>${x}</option>`).join('')}</select>`).join('')}
 </div><div id="memberTable"></div>`
}
function drawMembers(){
 const el=document.querySelector('#memberTable')
 if(!el)return
 const list=memberData.map((m,i)=>({...m,i,status:m.blocked?'Blocked':'Active'})).filter(m=>
 (!memberRole||m.role===memberRole.toLowerCase())&&(!memberState||m.status===memberState)&&
 [m.name,m.department,m.id].some(s=>s.toLowerCase().includes(memberQuery.toLowerCase().trim())))
 el.innerHTML=`<p role=status>${safe(memberNote)||list.length+' of '+memberData.length+' student and faculty accounts'}</p>
 <div class=inventory>${list.map(m=>`<div class=person>
 <button onclick="memberDialog(${m.i},'view')"><b>${safe(m.name[0].toUpperCase())}</b><span>${safe(m.name)}<em>${safe(m.id)}</em></span></button>
 <div class=capitalize>${m.role}<em>${safe(m.department)}</em></div>
 <span class="badge ${m.blocked?'blocked':''}">${m.status}</span>
 <div class=actions><button class=outline onclick="memberDialog(${m.i},'edit')">Edit</button>
 <button onclick="memberDialog(${m.i},'${m.blocked?'unblock':'block'}')">${m.blocked?'Unblock':'Block'}</button>
 <button class=danger aria-label="Delete account" title="Delete account" onclick="memberDialog(${m.i},'delete')">${icon('trash-2')}</button></div></div>`).join('')||'<div class=loanrow>No matching accounts.</div>'}</div>`
 lucide.createIcons()
}
function memberDialog(index,action){
 const m=memberData[index]
 const label={edit:'Save changes',block:'Block account',unblock:'Unblock account',delete:'Delete account'}[action]
 const info=`<p>${safe(m.name)} · ${safe(m.id)}<br>${m.role} · ${safe(m.department)}<br>${m.active} active loans · ${m.borrowed-m.active} returned</p>`
 if(action==='view')return modal(`<h2>Member details</h2>${info}<button class=primary onclick="memberDialog(${index},'edit')">Edit profile</button>`)
 const text={block:'This ends access and prevents new loans. Books can still be returned.',unblock:'This member can sign in and borrow again.',delete:m.active?'Return all books before deleting this account.':'This permanently deletes the account and anonymizes past loans.'}
 modal(`<h2>${action==='edit'?'Edit profile':label}</h2>${info}<form class=edit>
 ${action==='edit'?`<label>Full name<input required maxlength=70 name=name value="${safe(m.name)}"></label><label>Department<input required maxlength=80 name=department value="${safe(m.department)}"></label>`:`<p>${text[action]}</p>`}
 <p role=alert></p><div class=actions><button type=button onclick="dialog.close()">Cancel</button>
 <button class="primary ${['delete','block'].includes(action)?'red':''}" ${action==='delete'&&m.active?'disabled':''}>${label}</button></div></form>`)
 dialog.querySelector('form').onsubmit=async e=>{
  e.preventDefault()
  const form=e.target,body=new FormData(form)
  body.set('id',m.id);body.set('csrf',csrf);body.set('action',action)
  form.querySelector('.primary').disabled=true
  try{
   const r=await fetch('/admin/members',{method:'POST',body})
   if(!r.ok)throw Error(r.status===404?'Member no longer exists.':(await r.json()).error)
   sessionStorage.memberNote='Account '+({edit:'updated',block:'blocked',unblock:'unblocked',delete:'deleted'})[action]+'.'
   location.reload()
  }catch(err){form.querySelector('[role=alert]').textContent=err.message;form.querySelector('.primary').disabled=false}
 }
}
window.addEventListener('load',()=>{
 if(sessionStorage.memberNote){
  memberNote=sessionStorage.memberNote;sessionStorage.removeItem('memberNote');go(2)
 }
})
async function loadReport(){
 reportData=await adminData('reports/summary')
 if(page===6)render()
}
function reportPanel(){
 if(!reportData)return '<p>Preparing library statistics…</p>'
 const {date,stats:s,categories,months}=reportData
 const number=n=>n.toLocaleString('en-US')
 const bars=(rows,max)=>rows.map(([name,n])=>`<div class=plot><span>${safe(name)}</span><div><div style="width:${100*n/Math.max(max,1)}%"></div></div><span>${number(n)}</span></div>`).join('')
 const peak=Math.max(1,...months.flatMap(x=>x.slice(1)))
 const count=s.Students+s.Faculty
 return `<div class=toolbar><h1>Library reports</h1><div class=actions><a class=outline href="/admin/reports/pdf" download>↓ PDF</a><a class=primary href="/admin/reports/xlsx" download>↓ Excel</a></div></div>
 <p>Library snapshot · ${formatDay(date)} · Sample inventory</p>
 <div class=grid>${['Titles','Total copies','Available','Issued copies'].map(k=>`<div class=stats>${k}<h2>${number(s[k])}</h2></div>`).join('')}</div>
 <div class=reportGrid>
 <div class=chart><h2>Titles by category</h2>${bars(categories,categories[0]?.[1]||1)}</div>
 <div class=chart><h2>Member accounts</h2>
 <div class=demographics><div class=ring style="--share:${100*s.Students/Math.max(1,count)}%"><span>${count}</span></div>
 <div>● Students · ${s.Students}<p>● Faculty · ${s.Faculty}</p></div></div>
 <div class=member>Blocked members <span>${s.Blocked}</span></div><div class=member>Pending faculty <span>${s['Pending faculty']}</span></div></div></div>
 <div class=chart><h2>Circulation</h2><p>${s['Active loans']} active loans · ${s.Overdue} overdue · ${s.Returns} returns to date</p>
 <div class=monthly>${months.map(([month,a,b])=>`<div><div class=columns>${[a,b].map(n=>`<div style="height:${90*n/peak}px"><span>${n}</span></div>`).join('')}</div>${month.slice(5)}/${month.slice(2,4)}</div>`).join('')}</div>
 <p>● Issues &nbsp; <span style="color:#985523">● Returns</span> &nbsp; · &nbsp; ${s['Unassigned copies']} issued copies without borrower records are excluded from monthly totals.</p></div>`
}
