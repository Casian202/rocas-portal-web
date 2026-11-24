import React from 'react'

export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, err: '' }
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, err: error.message }
  }
  componentDidCatch(error, info) {
    console.error('[RoCas ErrorBoundary]:', error.message)
  }
  render() {
    if (this.state.hasError) {
      return null // în loc de crash — randăm null (gol, valid în React)
    }
    return this.props.children
  }
}
export default ErrorBoundary
