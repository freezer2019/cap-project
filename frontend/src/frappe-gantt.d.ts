declare module 'frappe-gantt' {
  export default class Gantt {
    constructor(wrapper: HTMLElement, tasks: {id:string;name:string;start:string;end:string;progress:number;dependencies:string;custom_class?:string}[], options?: {view_mode?:string;date_format?:string;move_dependencies?:boolean;on_click?:(task:{id:string})=>void;on_date_change?:(task:{id:string},start:Date,end:Date)=>void})
  }
}
