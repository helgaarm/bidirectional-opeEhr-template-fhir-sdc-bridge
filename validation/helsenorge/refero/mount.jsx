import React from "react"
import { createRoot } from "react-dom/client"
import { Provider } from "react-redux"
import { Refero, getFormData, store } from "@helsenorge/refero"

let root
const forbid = () => {
  window.unexpectedAction = true
  throw new Error("Unexpected form action")
}

function Host({ redux, input }) {
  // Acknowledge each committed render, including one that leaves the QR unchanged.
  React.useEffect(() => { window.rendered = true }, [input])
  return (
    <Provider store={redux}>
      <Refero
        {...input}
        authorized
        loginButton={<></>}
        resources={{}}
        submitButtonDisabled
        saveButtonDisabled
        onSave={forbid}
        onSubmit={forbid}
        onCancel={forbid}
        renderCustomActionButtons={() => <></>}
      />
    </Provider>
  )
}

// Only the language-switch probe deliberately reuses a tree and its store.
window.mount = input => {
  root?.unmount()
  const redux = store()
  window.currentResponse = () => getFormData(redux.getState())?.Content
  root = createRoot(document.getElementById("test"))
  window.rerender = props => {
    window.rendered = false
    root.render(<Host redux={redux} input={props} />)
  }
  window.rerender(input)
}
