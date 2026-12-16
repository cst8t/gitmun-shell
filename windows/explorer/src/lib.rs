#![cfg(windows)]

use gitmun_shell_core::{Action, action_visible};
use std::cell::{Cell, RefCell};
use std::ffi::{OsString, c_void};
use std::os::windows::ffi::OsStringExt;
use std::path::PathBuf;
use std::rc::Rc;
use std::sync::atomic::{AtomicUsize, Ordering};
use windows::Win32::Foundation::{
    CLASS_E_CLASSNOTAVAILABLE, CLASS_E_NOAGGREGATION, E_FAIL, E_INVALIDARG, E_NOINTERFACE,
    E_NOTIMPL, HMODULE, S_FALSE, S_OK,
};
use windows::Win32::System::Com::{
    CoTaskMemFree, IBindCtx, IClassFactory, IClassFactory_Impl, IServiceProvider,
};
use windows::Win32::System::LibraryLoader::{
    GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
    GetModuleFileNameW, GetModuleHandleExW,
};
use windows::Win32::System::Ole::{IObjectWithSite, IObjectWithSite_Impl};
use windows::Win32::System::SystemServices::SFGAO_FILESYSTEM;
use windows::Win32::UI::Shell::{
    ECF_DEFAULT, ECF_HASSUBCOMMANDS, ECS_ENABLED, ECS_HIDDEN, IEnumExplorerCommand,
    IEnumExplorerCommand_Impl, IExplorerCommand, IExplorerCommand_Impl, IFolderView,
    IPersistFolder2, IShellBrowser, IShellItem, IShellItemArray, SHCreateItemFromIDList, SHStrDupW,
    SID_STopLevelBrowser, SIGDN_FILESYSPATH,
};
use windows::core::{
    Error, GUID, HRESULT, IUnknown, Interface, PCWSTR, PWSTR, Ref, Result, implement,
};

const CLASS_ID: GUID = GUID::from_u128(0x47055fe4_2703_4523_acb6_e12425571b22);
type Site = Rc<RefCell<Option<IUnknown>>>;
static OBJECTS: AtomicUsize = AtomicUsize::new(0);
static LOCKS: AtomicUsize = AtomicUsize::new(0);

struct LiveObject;

impl LiveObject {
    fn new() -> Self {
        OBJECTS.fetch_add(1, Ordering::SeqCst);
        Self
    }
}

impl Drop for LiveObject {
    fn drop(&mut self) {
        OBJECTS.fetch_sub(1, Ordering::SeqCst);
    }
}

fn string_for_shell(value: &str) -> Result<PWSTR> {
    let wide: Vec<u16> = value.encode_utf16().chain(Some(0)).collect();
    unsafe { SHStrDupW(PCWSTR(wide.as_ptr())) }
}

fn module_path() -> Result<PathBuf> {
    unsafe {
        let mut module = HMODULE::default();
        GetModuleHandleExW(
            GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
            PCWSTR(DllGetClassObject as *const () as *const u16),
            &mut module,
        )?;
        let mut buffer = vec![0u16; 32768];
        let len = GetModuleFileNameW(Some(module), &mut buffer) as usize;
        if len == 0 || len == buffer.len() {
            return Err(Error::from_hresult(E_FAIL));
        }
        buffer.truncate(len);
        Ok(PathBuf::from(OsString::from_wide(&buffer)))
    }
}

fn executable_path() -> Result<PathBuf> {
    Ok(module_path()?.with_file_name("gitmun.exe"))
}

fn icon_resource_id(action: Action) -> u16 {
    match action {
        Action::Open => 101,
        Action::OpenNew => 102,
        Action::Update => 103,
        Action::Commit => 104,
        Action::Push => 105,
        Action::Add => 106,
        Action::Log => 107,
        Action::CloneHere => 108,
        Action::InitHere => 109,
    }
}

fn item_path(item: &IShellItem) -> Result<PathBuf> {
    unsafe {
        let required = SFGAO_FILESYSTEM;
        if item.GetAttributes(required)? & required != required {
            return Err(Error::from_hresult(E_INVALIDARG));
        }
        let value = item.GetDisplayName(SIGDN_FILESYSPATH)?;
        let path = PathBuf::from(OsString::from_wide(value.as_wide()));
        CoTaskMemFree(Some(value.0.cast()));
        Ok(path)
    }
}

fn selected_paths(items: Ref<IShellItemArray>, site: &Site) -> Result<Vec<PathBuf>> {
    unsafe {
        if let Some(items) = items.as_ref() {
            match items.GetCount()? {
                0 => (),
                count => {
                    return (0..count)
                        .map(|index| item_path(&items.GetItemAt(index)?))
                        .collect();
                }
            }
        }
        let site = site.borrow();
        let service: IServiceProvider = site
            .as_ref()
            .ok_or_else(|| Error::from_hresult(E_FAIL))?
            .cast()?;
        let browser: IShellBrowser = service.QueryService(&SID_STopLevelBrowser)?;
        let view: IFolderView = browser.QueryActiveShellView()?.cast()?;
        let folder: IShellItem = match view.GetFolder() {
            Ok(folder) => folder,
            Err(_) => {
                let persistent: IPersistFolder2 = view.GetFolder()?;
                let id = persistent.GetCurFolder()?;
                let folder = SHCreateItemFromIDList(id);
                CoTaskMemFree(Some(id.cast()));
                folder?
            }
        };
        Ok(vec![item_path(&folder)?])
    }
}

#[implement(IExplorerCommand, IObjectWithSite, Agile = false)]
struct Command {
    action: Option<Action>,
    site: Site,
    _lifetime: LiveObject,
}

impl IExplorerCommand_Impl for Command_Impl {
    fn GetTitle(&self, _: Ref<IShellItemArray>) -> Result<PWSTR> {
        string_for_shell(self.action.map(Action::label).unwrap_or("Gitmun"))
    }

    fn GetIcon(&self, _: Ref<IShellItemArray>) -> Result<PWSTR> {
        match self.action {
            Some(action) => {
                let path = module_path()?;
                string_for_shell(&format!(
                    "{},-{}",
                    path.to_string_lossy(),
                    icon_resource_id(action)
                ))
            }
            None => string_for_shell(&executable_path()?.to_string_lossy()),
        }
    }

    fn GetToolTip(&self, _: Ref<IShellItemArray>) -> Result<PWSTR> {
        Err(Error::from_hresult(E_NOTIMPL))
    }

    fn GetCanonicalName(&self) -> Result<GUID> {
        Ok(GUID::zeroed())
    }

    fn GetState(&self, items: Ref<IShellItemArray>, _: windows::core::BOOL) -> Result<u32> {
        let paths = match selected_paths(items, &self.site) {
            Ok(paths) => paths,
            Err(_) => return Ok(ECS_HIDDEN.0 as u32),
        };
        let visible = action_visible(self.action, &paths);
        Ok(if visible {
            ECS_ENABLED.0 as u32
        } else {
            ECS_HIDDEN.0 as u32
        })
    }

    fn Invoke(&self, items: Ref<IShellItemArray>, _: Ref<IBindCtx>) -> Result<()> {
        let action = self.action.ok_or_else(|| Error::from_hresult(E_NOTIMPL))?;
        let paths = selected_paths(items, &self.site)?;
        let exe = executable_path()?;
        action
            .command_for_paths(&exe, &paths)
            .map_err(|_| Error::from_hresult(E_INVALIDARG))?
            .spawn()
            .map(drop)
            .map_err(|error| Error::new(E_FAIL, error.to_string()))
    }

    fn GetFlags(&self) -> Result<u32> {
        Ok(if self.action.is_none() {
            ECF_HASSUBCOMMANDS.0 as u32
        } else {
            ECF_DEFAULT.0 as u32
        })
    }

    fn EnumSubCommands(&self) -> Result<IEnumExplorerCommand> {
        if self.action.is_some() {
            return Err(Error::from_hresult(E_NOTIMPL));
        }
        Ok(CommandEnumerator {
            index: Cell::new(0),
            site: self.site.clone(),
            _lifetime: LiveObject::new(),
        }
        .into())
    }
}

impl IObjectWithSite_Impl for Command_Impl {
    fn SetSite(&self, site: Ref<IUnknown>) -> Result<()> {
        *self.site.borrow_mut() = site.cloned();
        Ok(())
    }

    fn GetSite(&self, iid: *const GUID, result: *mut *mut c_void) -> Result<()> {
        unsafe {
            if result.is_null() || iid.is_null() {
                return Err(Error::from_hresult(E_INVALIDARG));
            }
            *result = std::ptr::null_mut();
            self.site
                .borrow()
                .as_ref()
                .ok_or_else(|| Error::from_hresult(E_NOINTERFACE))?
                .query(iid, result)
                .ok()
        }
    }
}

#[implement(IEnumExplorerCommand, Agile = false)]
struct CommandEnumerator {
    index: Cell<usize>,
    site: Site,
    _lifetime: LiveObject,
}

impl IEnumExplorerCommand_Impl for CommandEnumerator_Impl {
    fn Next(
        &self,
        count: u32,
        commands: *mut Option<IExplorerCommand>,
        fetched: *mut u32,
    ) -> HRESULT {
        if commands.is_null() || (count != 1 && fetched.is_null()) {
            return E_INVALIDARG;
        }
        let mut written = 0;
        while written < count {
            let Some(action) = Action::ALL.get(self.index.get()).copied() else {
                break;
            };
            let command: IExplorerCommand = Command {
                action: Some(action),
                site: self.site.clone(),
                _lifetime: LiveObject::new(),
            }
            .into();
            unsafe {
                commands.add(written as usize).write(Some(command));
            }
            self.index.set(self.index.get() + 1);
            written += 1;
        }
        if !fetched.is_null() {
            unsafe {
                *fetched = written;
            }
        }
        if written == count { S_OK } else { S_FALSE }
    }

    fn Skip(&self, count: u32) -> Result<()> {
        self.index.set(
            self.index
                .get()
                .saturating_add(count as usize)
                .min(Action::ALL.len()),
        );
        Ok(())
    }

    fn Reset(&self) -> Result<()> {
        self.index.set(0);
        Ok(())
    }

    fn Clone(&self) -> Result<IEnumExplorerCommand> {
        Ok(CommandEnumerator {
            index: Cell::new(self.index.get()),
            site: self.site.clone(),
            _lifetime: LiveObject::new(),
        }
        .into())
    }
}

#[implement(IClassFactory)]
struct ClassFactory {
    _lifetime: LiveObject,
}

impl IClassFactory_Impl for ClassFactory_Impl {
    fn CreateInstance(
        &self,
        outer: Ref<IUnknown>,
        iid: *const GUID,
        result: *mut *mut c_void,
    ) -> Result<()> {
        if !outer.is_null() {
            return Err(Error::from_hresult(CLASS_E_NOAGGREGATION));
        }
        if result.is_null() || iid.is_null() {
            return Err(Error::from_hresult(E_INVALIDARG));
        }
        unsafe {
            *result = std::ptr::null_mut();
            let command: IExplorerCommand = Command {
                action: None,
                site: Rc::new(RefCell::new(None)),
                _lifetime: LiveObject::new(),
            }
            .into();
            command.query(iid, result).ok()
        }
    }

    fn LockServer(&self, lock: windows::core::BOOL) -> Result<()> {
        if lock.as_bool() {
            LOCKS.fetch_add(1, Ordering::SeqCst);
            return Ok(());
        }

        let mut count = LOCKS.load(Ordering::SeqCst);
        while count > 0 {
            match LOCKS.compare_exchange_weak(count, count - 1, Ordering::SeqCst, Ordering::SeqCst)
            {
                Ok(_) => return Ok(()),
                Err(current) => count = current,
            }
        }
        Err(Error::from_hresult(E_FAIL))
    }
}

#[unsafe(no_mangle)]
/// # Safety
/// The arguments must be valid COM class factory pointers supplied by the caller.
pub unsafe extern "system" fn DllGetClassObject(
    class: *const GUID,
    iid: *const GUID,
    result: *mut *mut c_void,
) -> HRESULT {
    if class.is_null() || iid.is_null() || result.is_null() {
        return E_INVALIDARG;
    }
    unsafe {
        *result = std::ptr::null_mut();
        if *class != CLASS_ID {
            return CLASS_E_CLASSNOTAVAILABLE;
        }
        let factory: IClassFactory = ClassFactory {
            _lifetime: LiveObject::new(),
        }
        .into();
        factory.query(iid, result)
    }
}

#[unsafe(no_mangle)]
pub extern "system" fn DllCanUnloadNow() -> HRESULT {
    if OBJECTS.load(Ordering::SeqCst) == 0 && LOCKS.load(Ordering::SeqCst) == 0 {
        S_OK
    } else {
        S_FALSE
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn class_factory_exposes_all_actions_in_order() {
        unsafe {
            let mut factory_ptr = std::ptr::null_mut();
            assert_eq!(
                DllGetClassObject(&CLASS_ID, &IClassFactory::IID, &mut factory_ptr),
                S_OK
            );
            let factory = IClassFactory::from_raw(factory_ptr);
            let command: IExplorerCommand = factory.CreateInstance(None).unwrap();
            assert_eq!(command.GetFlags().unwrap(), ECF_HASSUBCOMMANDS.0 as u32);
            let icon = command.GetIcon(None).unwrap();
            assert_eq!(
                String::from_utf16_lossy(icon.as_wide()),
                executable_path().unwrap().to_string_lossy()
            );
            CoTaskMemFree(Some(icon.0.cast()));
            let commands = command.EnumSubCommands().unwrap();
            let mut actual = Vec::new();
            for (index, action) in Action::ALL.into_iter().enumerate() {
                let mut item = [None];
                assert_eq!(commands.Next(&mut item, None), S_OK);
                let child = item[0].as_ref().unwrap();
                assert_eq!(child.GetFlags().unwrap(), ECF_DEFAULT.0 as u32);
                let name = child.GetTitle(None).unwrap();
                actual.push(String::from_utf16_lossy(name.as_wide()));
                CoTaskMemFree(Some(name.0.cast()));
                assert_eq!(actual.last().unwrap(), action.label());
                let icon = child.GetIcon(None).unwrap();
                assert_eq!(
                    String::from_utf16_lossy(icon.as_wide()),
                    format!(
                        "{},-{}",
                        module_path().unwrap().to_string_lossy(),
                        101 + index
                    )
                );
                CoTaskMemFree(Some(icon.0.cast()));
            }
            let mut item = [None];
            assert_eq!(commands.Next(&mut item, None), S_FALSE);
            commands.Reset().unwrap();
            assert_eq!(commands.Next(&mut item, None), S_OK);
        }
    }

    #[test]
    fn server_unlock_requires_a_matching_lock() {
        let factory: IClassFactory = ClassFactory {
            _lifetime: LiveObject::new(),
        }
        .into();
        unsafe {
            factory.LockServer(true).unwrap();
            factory.LockServer(false).unwrap();
            assert_eq!(factory.LockServer(false).unwrap_err().code(), E_FAIL);
        }
    }

    #[test]
    fn unknown_class_is_rejected() {
        unsafe {
            let mut factory = std::ptr::null_mut();
            assert_eq!(
                DllGetClassObject(&GUID::zeroed(), &IClassFactory::IID, &mut factory),
                CLASS_E_CLASSNOTAVAILABLE
            );
            assert!(factory.is_null());
        }
    }
}
