function cookie(name:string) {return document.cookie.split('; ').find(x=>x.startsWith(name+'='))?.split('=')[1] || ''}
export async function initCsrf(){await fetch('/api/csrf/',{credentials:'include'})}
export async function api<T>(path:string,method='GET',body?:unknown):Promise<T>{
  const form=body instanceof FormData
  const response=await fetch('/api/'+path.replace(/^\//,''),{method,credentials:'include',headers:{...(form?{}:{'Content-Type':'application/json'}),...(method==='GET'?{}:{'X-CSRFToken':decodeURIComponent(cookie('csrftoken'))})},body:body===undefined?undefined:form?body:JSON.stringify(body)})
  if(!response.ok){let detail='Enregistrement impossible.';try{const data=await response.json();detail=typeof data.detail==='string'?data.detail:JSON.stringify(data)}catch{}throw new Error(detail)}
  return response.status===204?undefined as T:response.json()
}
export const name=(u:{first_name:string;last_name:string;username:string})=>`${u.first_name} ${u.last_name}`.trim()||u.username
export const initials=(u:{first_name:string;last_name:string;username:string})=>name(u).split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase()
export const statusNames:Record<string,string>={todo:'À faire',doing:'En cours',late:'En retard',done:'Terminées'}
export const priorityNames:Record<string,string>={urgent:'Urgente',important:'Importante',medium:'Moyenne',low:'Faible'}
export const colors:Record<string,string>={todo:'#8592a7',doing:'#4b84de',late:'#e35f67',done:'#46b998'}
export const today=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Paris',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date())
export const iso=(date:Date)=>`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`
export const dateLabel=(v:string|null)=>v?new Date(v+'T12:00:00').toLocaleDateString('fr-FR',{day:'numeric',month:'short'}):'—'
